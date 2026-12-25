from typing import Any
from uuid import UUID

from django.db.models import Max

from apps.common.errors import (
    DomainValidationError,
)
from apps.discipline.domain.card_reasons import (
    SECOND_CAUTION_REASON,
)
from apps.discipline.domain.policies import validate_reason
from apps.matches.infrastructure.db.models import Match, MatchEvent


def _voided_event_ids(match: Match) -> set[UUID]:
    """Возвращает базовые события append-only protocol, которые уже были помечены как аннулированные."""
    return set(
        MatchEvent.objects.filter(
            match=match,
            type=MatchEvent.Type.VOID,
            target_event__isnull=False,
        ).values_list("target_event_id", flat=True)
    )


def validate_card_event(
    match: Match,
    event_data: dict[str, Any],
    *,
    ignored_event_ids: set[UUID] | None = None,
) -> None:
    """Проверяет причину, связанную с карточкой, временной контекст и факт удаления."""
    event_type = event_data["type"]
    entry_id = event_data.get("entry_id")
    player_id = event_data.get("entry_player_id")
    regulation = match.tournament.regulation if event_type in ("yellow", "red") else {}
    if not validate_reason(regulation, event_data):
        return

    ignored = ignored_event_ids or set()
    voided_ids = _voided_event_ids(match) | ignored
    active_red = MatchEvent.objects.filter(
        match=match,
        type=MatchEvent.Type.RED,
        entry_id=entry_id,
        player_id=player_id,
    ).exclude(pk__in=voided_ids)
    if active_red.exists():
        raise DomainValidationError("A sent-off player cannot receive another card")


def reconcile_second_caution_dismissals(match: Match) -> list[MatchEvent]:
    """Создает или аннулирует системные отмены, приводя их в соответствие с актуальной историей предупреждений."""
    voided_ids = _voided_event_ids(match)
    cautions_by_player: dict[tuple[int, int], list[MatchEvent]] = {}
    cautions = (
        MatchEvent.objects.filter(match=match, type=MatchEvent.Type.YELLOW)
        .exclude(pk__in=voided_ids)
        .order_by("seq")
    )
    for caution in cautions:
        cautions_by_player.setdefault((caution.entry_id, caution.player_id), []).append(caution)
    expected_sources = {
        player_key: cautions[1]
        for player_key, cautions in cautions_by_player.items()
        if len(cautions) >= 2
    }

    created_events: list[MatchEvent] = []
    generated_dismissals = list(
        MatchEvent.objects.filter(
            match=match,
            type=MatchEvent.Type.RED,
            derived_from_event__isnull=False,
        ).select_related("derived_from_event")
    )
    active_by_source = {
        event.derived_from_event_id: event
        for event in generated_dismissals
        if event.pk not in voided_ids
    }

    last_seq = MatchEvent.objects.filter(match=match).aggregate(value=Max("seq"))["value"] or 0
    for dismissal in generated_dismissals:
        source = dismissal.derived_from_event
        expected = expected_sources.get((dismissal.entry_id, dismissal.player_id))
        if dismissal.pk not in voided_ids and (expected is None or expected.pk != source.pk):
            last_seq += 1
            void_event = MatchEvent.objects.create(
                match=match,
                seq=last_seq,
                type=MatchEvent.Type.VOID,
                target_event=dismissal,
                source=MatchEvent.Source.SYSTEM,
            )
            void_event.voided = False
            created_events.append(void_event)

    voided_ids = _voided_event_ids(match)
    active_red_by_player = set(
        MatchEvent.objects.filter(match=match, type=MatchEvent.Type.RED)
        .exclude(pk__in=voided_ids)
        .values_list("entry_id", "player_id")
    )
    for (entry_id, player_id), source in expected_sources.items():
        if (entry_id, player_id) in active_red_by_player:
            continue
        existing = active_by_source.get(source.pk)
        if existing is not None and existing.pk not in voided_ids:
            continue
        last_seq += 1
        dismissal = MatchEvent.objects.create(
            match=match,
            seq=last_seq,
            type=MatchEvent.Type.RED,
            entry_id=entry_id,
            player_id=player_id,
            card_reason=SECOND_CAUTION_REASON,
            period=source.period,
            clock_ms=source.clock_ms,
            minute=source.minute,
            second=source.second,
            source=MatchEvent.Source.SYSTEM,
            derived_from_event=source,
        )
        dismissal.voided = False
        created_events.append(dismissal)
    return created_events
