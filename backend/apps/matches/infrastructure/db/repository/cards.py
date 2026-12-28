from typing import Any
from uuid import UUID

from django.db.models import Max

from apps.discipline.application.public import DisciplineOperations
from apps.discipline.domain.card_reasons import (
    SECOND_CAUTION_REASON,
)
from apps.discipline.domain.dismissals import CardEvent
from apps.matches.infrastructure.db.models import Match, MatchEvent


def _voided_event_ids(match: Match | int) -> set[UUID]:
    """Возвращает базовые события append-only protocol, которые уже были помечены как аннулированные."""
    return set(
        MatchEvent.objects.filter(
            match_id=match if isinstance(match, int) else match.id,
            type=MatchEvent.Type.VOID,
            target_event__isnull=False,
        ).values_list("target_event_id", flat=True)
    )


def validate_card_event(
    match: Match,
    event_data: dict[str, Any],
    *,
    ignored_event_ids: set[UUID] | None = None,
    discipline: DisciplineOperations,
) -> None:
    """Проверяет причину, связанную с карточкой, временной контекст и факт удаления."""
    event_type = event_data["type"]
    entry_id = event_data.get("entry_id")
    player_id = event_data.get("entry_player_id")
    regulation = match.tournament.regulation if event_type in ("yellow", "red") else {}
    if not discipline.validate_reason(regulation, event_data):
        return

    ignored = ignored_event_ids or set()
    voided_ids = _voided_event_ids(match) | ignored
    active_red = MatchEvent.objects.filter(
        match=match,
        type=MatchEvent.Type.RED,
        entry_id=entry_id,
        player_id=player_id,
    ).exclude(pk__in=voided_ids)
    discipline.require_not_dismissed(active_red.exists())


def reconcile_second_caution_dismissals(
    match: Match, discipline: DisciplineOperations
) -> list[MatchEvent]:
    """Создает или аннулирует системные отмены, приводя их в соответствие с актуальной историей предупреждений."""
    voided_ids = _voided_event_ids(match)
    cautions = list(
        MatchEvent.objects.filter(match=match, type=MatchEvent.Type.YELLOW)
        .exclude(pk__in=voided_ids)
        .order_by("seq")
    )
    dismissals = list(MatchEvent.objects.filter(match=match, type=MatchEvent.Type.RED))

    def snapshot(event: MatchEvent) -> CardEvent:
        return CardEvent(
            event.id, event.entry_id, event.player_id, event.seq, event.derived_from_event_id
        )

    plan = discipline.reconcile(
        [snapshot(event) for event in cautions],
        [snapshot(event) for event in dismissals],
        voided_ids,
    )
    created_events = []
    last_seq = MatchEvent.objects.filter(match=match).aggregate(value=Max("seq"))["value"] or 0
    for target_id in plan.void_ids:
        last_seq += 1
        event = MatchEvent.objects.create(
            match=match,
            seq=last_seq,
            type=MatchEvent.Type.VOID,
            target_event_id=target_id,
            source=MatchEvent.Source.SYSTEM,
        )
        event.voided = False
        created_events.append(event)
    by_id = {event.id: event for event in cautions}
    for source_id in plan.caution_ids:
        source = by_id[source_id]
        last_seq += 1
        dismissal = MatchEvent.objects.create(
            match=match,
            seq=last_seq,
            type=MatchEvent.Type.RED,
            entry_id=source.entry_id,
            player_id=source.player_id,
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
