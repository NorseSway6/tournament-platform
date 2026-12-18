from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.common.errors import (
    ConflictError,
    DomainValidationError,
    NotFoundError,
    ResourceLockedError,
)
from apps.matches.card_reasons import (
    RED_REASONS,
    SECOND_CAUTION_REASON,
    YELLOW_REASONS,
    is_reason_enabled,
)
from apps.matches.models import Match, MatchEvent
from apps.matches.services.lineups import is_match_player_eligible
from apps.teams.models import EntryPlayer

# Срок жизни аренды матча и поля строки Match, в которых она хранится.
MATCH_LEASE_SECONDS = 90
LEASE_FIELDS = ["lease_token", "lease_judge", "lease_expires_at"]

# События, которые должны быть привязаны к конкретному игроку заявки.
PLAYER_REQUIRED_EVENT_TYPES = frozenset(
    {
        MatchEvent.Type.OWN_GOAL,
        MatchEvent.Type.YELLOW,
        MatchEvent.Type.RED,
        MatchEvent.Type.SUBSTITUTION,
    }
)
EVENTS_REQUIRING_ENTRY = frozenset(
    {
        MatchEvent.Type.SHOT,
        MatchEvent.Type.OWN_GOAL,
        MatchEvent.Type.PENALTY_AWARDED,
        MatchEvent.Type.SHOOTOUT_KICK,
        MatchEvent.Type.FOUL,
        MatchEvent.Type.OFFSIDE,
        MatchEvent.Type.RESTART,
        MatchEvent.Type.INJURY,
        MatchEvent.Type.YELLOW,
        MatchEvent.Type.RED,
        MatchEvent.Type.SUBSTITUTION,
    }
)
TIMED_EVENT_TYPES = EVENTS_REQUIRING_ENTRY


def validate_player_event_fields(
    event_type: str, entry_id: int | None, player_id: int | None
) -> None:
    """Требует команду и игрока для событий, которые относятся к конкретному футболисту."""
    if event_type not in PLAYER_REQUIRED_EVENT_TYPES:
        return
    if entry_id is None:
        raise DomainValidationError("This event type requires entry_id")
    if player_id is None:
        raise DomainValidationError("This event type requires entry_player_id")


def _get_match_for_update(match_id: int) -> Match:
    """Загружает строку матча под блокировкой для последовательных изменений."""
    match = Match.objects.select_for_update().filter(pk=match_id).first()
    if match is None:
        raise NotFoundError("Match not found")
    return match


def _clear_expired_lease(match: Match) -> None:
    """Сбрасывает в памяти истёкшую аренду перед дальнейшими проверками."""
    if match.lease_expires_at is not None and match.lease_expires_at <= timezone.now():
        match.lease_token = None
        match.lease_judge = None
        match.lease_expires_at = None


def _renew_lease(match: Match) -> None:
    """Продлевает аренду матча после успешной операции судьи."""
    match.lease_expires_at = timezone.now() + timedelta(seconds=MATCH_LEASE_SECONDS)
    match.save(update_fields=["lease_expires_at"])


def _require_lease(match: Match, token: UUID, judge_id: int) -> None:
    """Проверяет токен аренды и владельца для изменения протокола матча."""
    if (
        match.lease_token is None
        or match.lease_expires_at is None
        or match.lease_expires_at <= timezone.now()
    ):
        raise ResourceLockedError("Lease is missing or expired", code="lease_expired")
    if match.lease_token != token or match.lease_judge_id != judge_id:
        raise ResourceLockedError("Lease token or owner does not match", code="lease_invalid")


def acquire_match_lease(match_id: int, judge_id: int) -> dict[str, Any]:
    """Открывает матч для указанного судьи или возвращает его текущую аренду."""
    with transaction.atomic():
        match = _get_match_for_update(match_id)
        _clear_expired_lease(match)
        if match.lease_token is not None and match.lease_judge_id != judge_id:
            raise ConflictError("Match already has an active lease", code="lease_taken")
        if match.status in (
            Match.Status.CANCELLED,
            Match.Status.CONFIRMED,
            Match.Status.TECHNICAL,
            Match.Status.POSTPONED,
        ):
            raise ConflictError(
                "This match cannot be leased in its current status", code="lease_status_invalid"
            )
        if match.home_entry_id is None or match.away_entry_id is None:
            raise ConflictError(
                "Both match participants must be assigned before leasing",
                code="participants_missing",
            )

        if match.lease_token is None:
            match.lease_token = uuid4()
            match.lease_judge_id = judge_id
        match.lease_expires_at = timezone.now() + timedelta(seconds=MATCH_LEASE_SECONDS)

        fields_to_update = set(LEASE_FIELDS)
        if match.status in (Match.Status.SCHEDULED, Match.Status.LINEUPS_OPEN):
            match.status = Match.Status.LIVE
            match.started_at = match.started_at or timezone.now()
            match.home_score = match.home_score if match.home_score is not None else 0
            match.away_score = match.away_score if match.away_score is not None else 0
            fields_to_update.update({"status", "started_at", "home_score", "away_score"})
        elif match.status == Match.Status.LIVE and match.home_score is None:
            match.home_score = 0
            match.away_score = 0
            fields_to_update.update({"home_score", "away_score"})

        match.save(update_fields=sorted(fields_to_update))
        return {
            "match_id": match.id,
            "lease_token": match.lease_token,
            "expires_at": match.lease_expires_at,
            "expires_in_seconds": MATCH_LEASE_SECONDS,
        }


def renew_match_lease(match_id: int, judge_id: int, lease_token: UUID) -> dict[str, Any]:
    """Extends the active judge lease without changing its token."""
    with transaction.atomic():
        match = _get_match_for_update(match_id)
        _require_lease(match, lease_token, judge_id)
        _renew_lease(match)
        return {
            "match_id": match_id,
            "lease_token": match.lease_token,
            "expires_at": match.lease_expires_at,
            "expires_in_seconds": MATCH_LEASE_SECONDS,
        }


def release_match_lease(match_id: int, judge_id: int, lease_token: UUID) -> dict[str, Any]:
    """Releases the active lease while leaving the match protocol intact."""
    with transaction.atomic():
        match = _get_match_for_update(match_id)
        _require_lease(match, lease_token, judge_id)
        match.lease_token = None
        match.lease_judge = None
        match.lease_expires_at = None
        match.save(update_fields=LEASE_FIELDS)
        return {"match_id": match_id, "released": True}


def takeover_match_lease(match_id: int, judge_id: int) -> dict[str, Any]:
    """Takes over a live match lease only when it is absent or already expired."""
    with transaction.atomic():
        match = _get_match_for_update(match_id)
        if match.status != Match.Status.LIVE:
            raise ConflictError("Only a live match can be taken over", code="match_not_live")
        _clear_expired_lease(match)
        if match.lease_token is not None:
            raise ConflictError(
                "An active lease cannot be taken over; wait for expiry or ask an organizer",
                code="lease_active",
            )
        match.lease_token = uuid4()
        match.lease_judge_id = judge_id
        match.lease_expires_at = timezone.now() + timedelta(seconds=MATCH_LEASE_SECONDS)
        match.save(update_fields=LEASE_FIELDS)
        return {
            "match_id": match_id,
            "lease_token": match.lease_token,
            "expires_at": match.lease_expires_at,
            "expires_in_seconds": MATCH_LEASE_SECONDS,
        }


def judge_match_ids(judge_id: int) -> set[int]:
    """Возвращает матчи, арендованные указанным судьёй и ещё не истёкшие."""
    return set(
        Match.objects.filter(
            lease_judge_id=judge_id,
            lease_token__isnull=False,
            lease_expires_at__gt=timezone.now(),
        ).values_list("id", flat=True)
    )


def validate_match_event(match: Match, event_data: dict[str, Any]) -> MatchEvent | None:
    """Проверяет участников, игрока и целевое событие протокола."""
    entry_id = event_data["entry_id"]
    player_id = event_data["entry_player_id"]
    related_player_id = event_data.get("related_entry_player_id")
    target_event_id = event_data.get("target_event_id")
    event_type = event_data["type"]
    assistant_id = event_data.get("assistant_entry_player_id")
    goalkeeper_id = event_data.get("goalkeeper_entry_player_id")
    linked_event_id = event_data.get("linked_event_id")
    shot_outcome = event_data.get("shot_outcome")
    goal_kind = event_data.get("goal_kind")
    restart_kind = event_data.get("restart_kind")
    shootout_number = event_data.get("shootout_number")
    participant_ids = {match.home_entry_id, match.away_entry_id} - {None}

    if entry_id is not None and entry_id not in participant_ids:
        raise DomainValidationError("Event entry must be one of the match participants")
    validate_player_event_fields(event_type, entry_id, player_id)
    if event_type in EVENTS_REQUIRING_ENTRY and entry_id is None:
        raise DomainValidationError("This event type requires entry_id")
    if event_type in TIMED_EVENT_TYPES and event_data.get("period") is None:
        raise DomainValidationError("This event type requires period")
    if player_id is not None and (
        entry_id is None or not EntryPlayer.objects.filter(pk=player_id, entry_id=entry_id).exists()
    ):
        raise DomainValidationError("entry_player_id must belong to entry_id")
    if related_player_id is not None and (
        entry_id is None
        or not EntryPlayer.objects.filter(pk=related_player_id, entry_id=entry_id).exists()
    ):
        raise DomainValidationError("related_entry_player_id must belong to entry_id")
    if event_type == MatchEvent.Type.SUBSTITUTION:
        if player_id is None or related_player_id is None:
            raise DomainValidationError("Substitution events require both player IDs")
        if player_id == related_player_id:
            raise DomainValidationError("A substitution requires two different players")
    elif related_player_id is not None:
        raise DomainValidationError("related_entry_player_id is only valid for substitution")

    if (
        assistant_id is not None
        and not EntryPlayer.objects.filter(pk=assistant_id, entry_id=entry_id).exists()
    ):
        raise DomainValidationError("assistant_entry_player_id must belong to entry_id")
    if goalkeeper_id is not None:
        opponent_ids = participant_ids - {entry_id}
        if not EntryPlayer.objects.filter(pk=goalkeeper_id, entry_id__in=opponent_ids).exists():
            raise DomainValidationError(
                "goalkeeper_entry_player_id must belong to the opposing team"
            )

    player_references = [
        (entry_id, player_id),
        (entry_id, related_player_id),
        (entry_id, assistant_id),
    ]
    if goalkeeper_id is not None:
        opponent_entry_id = next(iter(participant_ids - {entry_id}), None)
        player_references.append((opponent_entry_id, goalkeeper_id))
    if any(
        referenced_player_id is not None
        and referenced_entry_id is not None
        and not is_match_player_eligible(match.id, referenced_entry_id, referenced_player_id)
        for referenced_entry_id, referenced_player_id in player_references
    ):
        raise DomainValidationError("Player must be included in the match lineup or active roster")

    if event_type == MatchEvent.Type.SHOT:
        if shot_outcome not in MatchEvent.ShotOutcome.values:
            raise DomainValidationError("shot_outcome is required for shot events")
        if event_data.get("period") == MatchEvent.Period.PENALTIES:
            raise DomainValidationError("Use shootout_kick for penalty shoot-out attempts")
        if shot_outcome == MatchEvent.ShotOutcome.GOAL:
            if player_id is None or goal_kind is None:
                raise DomainValidationError("A goal requires entry_player_id and goal_kind")
        elif goal_kind is not None:
            raise DomainValidationError("goal_kind is only valid when shot_outcome is goal")
        if assistant_id is not None:
            if goal_kind not in (
                MatchEvent.GoalKind.OPEN_PLAY,
                MatchEvent.GoalKind.OTHER_SET_PIECE,
            ):
                raise DomainValidationError(
                    "An assistant is only valid for open-play or set-piece goals"
                )
            if assistant_id == player_id:
                raise DomainValidationError("The scorer cannot be their own assistant")
        if goalkeeper_id is not None and shot_outcome != MatchEvent.ShotOutcome.SAVED:
            raise DomainValidationError("goalkeeper_entry_player_id is only valid for saved shots")
        if goal_kind == MatchEvent.GoalKind.PENALTY and linked_event_id is None:
            raise DomainValidationError("A penalty goal must reference its penalty_awarded event")
        if (
            linked_event_id is not None
            and shot_outcome == MatchEvent.ShotOutcome.GOAL
            and goal_kind != MatchEvent.GoalKind.PENALTY
        ):
            raise DomainValidationError(
                "A shot linked to a penalty award must have goal_kind=penalty"
            )
        if linked_event_id is not None:
            linked = MatchEvent.objects.filter(
                pk=linked_event_id,
                match=match,
                type=MatchEvent.Type.PENALTY_AWARDED,
                entry_id=entry_id,
            ).first()
            if linked is None or linked.id in _voided_event_ids(match):
                raise DomainValidationError(
                    "linked_event_id must reference an active penalty award for this team"
                )
            if (
                MatchEvent.objects.filter(
                    match=match,
                    type=MatchEvent.Type.SHOT,
                    linked_event_id=linked_event_id,
                )
                .exclude(pk__in=_voided_event_ids(match))
                .exists()
            ):
                raise DomainValidationError("A penalty award can have only one active shot")
    elif event_type != MatchEvent.Type.SHOOTOUT_KICK and any(
        value is not None for value in (shot_outcome, goal_kind, assistant_id, goalkeeper_id)
    ):
        raise DomainValidationError("Shot fields are only valid for shot events")

    if (
        event_type == MatchEvent.Type.OWN_GOAL
        and event_data.get("period") == MatchEvent.Period.PENALTIES
    ):
        raise DomainValidationError("Own goals cannot be recorded during a penalty shoot-out")
    if event_type == MatchEvent.Type.SHOOTOUT_KICK:
        if event_data.get("period") != MatchEvent.Period.PENALTIES:
            raise DomainValidationError("Shoot-out kicks require the penalties period")
        if shot_outcome not in MatchEvent.ShootoutOutcome.values or shootout_number is None:
            raise DomainValidationError("Shoot-out kicks require an outcome and shootout_number")
        if any(
            value is not None for value in (goal_kind, assistant_id, goalkeeper_id, linked_event_id)
        ):
            raise DomainValidationError("Regular shot fields are not valid for shoot-out kicks")
        if (
            MatchEvent.objects.filter(
                match=match,
                type=MatchEvent.Type.SHOOTOUT_KICK,
                shootout_number=shootout_number,
            )
            .exclude(pk__in=_voided_event_ids(match))
            .exists()
        ):
            raise DomainValidationError("shootout_number must be unique within the match")
    elif shootout_number is not None:
        raise DomainValidationError("shootout_number is only valid for shootout_kick events")
    if event_type == MatchEvent.Type.RESTART:
        if restart_kind not in MatchEvent.RestartKind.values:
            raise DomainValidationError("restart_kind is required for restart events")
    elif restart_kind is not None:
        raise DomainValidationError("restart_kind is only valid for restart events")
    if linked_event_id is not None and event_type != MatchEvent.Type.SHOT:
        raise DomainValidationError("linked_event_id is only valid for shot events")

    validate_card_event(match, event_data)

    if event_type in (MatchEvent.Type.VOID, MatchEvent.Type.REVIEW_OK):
        if target_event_id is None:
            raise DomainValidationError("Revision events require target_event_id")
        target = MatchEvent.objects.filter(pk=target_event_id, match=match).first()
        if target is None or target.type in (MatchEvent.Type.VOID, MatchEvent.Type.REVIEW_OK):
            raise DomainValidationError("target_event_id must reference a base event in this match")
        if target.derived_from_event_id is not None:
            raise DomainValidationError(
                "A generated dismissal can only be cancelled by correcting its caution"
            )
        return target
    if target_event_id is not None:
        raise DomainValidationError("target_event_id is only valid for revision events")
    return None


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
    reason_code = event_data.get("reason_code")
    reason_note = (event_data.get("reason_note") or "").strip()
    event_data["reason_note"] = reason_note

    if event_type not in (MatchEvent.Type.YELLOW, MatchEvent.Type.RED):
        if reason_code is not None or reason_note:
            raise DomainValidationError("Card reason fields are only valid for card events")
        return

    if event_data.get("period") is None:
        raise DomainValidationError("Card events require period")
    if reason_code is None:
        raise DomainValidationError("Card events require reason_code")
    if event_type == MatchEvent.Type.YELLOW:
        allowed_reasons = YELLOW_REASONS
    else:
        if reason_code == SECOND_CAUTION_REASON:
            raise DomainValidationError("Second caution dismissal is generated automatically")
        allowed_reasons = RED_REASONS
    if reason_code not in allowed_reasons:
        raise DomainValidationError("reason_code does not apply to this card type")
    if not is_reason_enabled(match.tournament.regulation, reason_code):
        raise DomainValidationError("reason_code is disabled by the tournament regulation")
    if reason_code == "other" and not reason_note:
        raise DomainValidationError("reason_note is required for the other reason")
    if reason_code != "other" and reason_note:
        raise DomainValidationError("reason_note is only valid for the other reason")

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


def calculate_match_score(match: Match) -> tuple[int, int]:
    """Рассчитывает счёт по голам и отменам из журнала событий."""
    events = list(
        MatchEvent.objects.filter(match=match).values(
            "id", "type", "entry_id", "target_event_id", "period", "shot_outcome"
        )
    )
    voided_ids = {
        event["target_event_id"]
        for event in events
        if event["type"] == MatchEvent.Type.VOID and event["target_event_id"] is not None
    }
    scores = {match.home_entry_id: 0, match.away_entry_id: 0}
    for event in events:
        if event["period"] == MatchEvent.Period.PENALTIES:
            continue
        if event["type"] == MatchEvent.Type.SHOT:
            if event["shot_outcome"] != MatchEvent.ShotOutcome.GOAL:
                continue
        elif event["type"] != MatchEvent.Type.OWN_GOAL:
            continue
        if event["id"] in voided_ids:
            continue
        entry_id = event["entry_id"]
        if entry_id not in scores:
            continue
        scoring_entry_id = entry_id
        if event["type"] == MatchEvent.Type.OWN_GOAL:
            scoring_entry_id = (
                match.away_entry_id if entry_id == match.home_entry_id else match.home_entry_id
            )
        scores[scoring_entry_id] += 1
    return scores[match.home_entry_id], scores[match.away_entry_id]


def void_linked_penalty_shots(match: Match, penalty_event: MatchEvent) -> list[MatchEvent]:
    """Аннулирует попытку, связанную с отменённым назначением пенальти."""
    voided_ids = _voided_event_ids(match)
    linked_shots = MatchEvent.objects.filter(
        match=match,
        type=MatchEvent.Type.SHOT,
        linked_event=penalty_event,
    ).exclude(pk__in=voided_ids)
    last_seq = MatchEvent.objects.filter(match=match).aggregate(value=Max("seq"))["value"] or 0
    events = []
    for shot in linked_shots:
        last_seq += 1
        event = MatchEvent.objects.create(
            match=match,
            seq=last_seq,
            type=MatchEvent.Type.VOID,
            target_event=shot,
            source=MatchEvent.Source.SYSTEM,
        )
        event.voided = False
        events.append(event)
    return events


def append_match_event(
    match_id: int, judge_id: int, event_data: dict[str, Any]
) -> tuple[dict[str, Any], bool]:
    """Appends or deduplicates one event and returns updated score and sequence."""
    lease_token = event_data.pop("lease_token")
    generated_events: list[MatchEvent] = []
    if event_data["clock_ms"] is None and (
        event_data["minute"] is not None or event_data["second"] is not None
    ):
        event_data["clock_ms"] = (event_data["minute"] or 0) * 60_000 + (
            event_data["second"] or 0
        ) * 1_000
    if event_data["clock_ms"] is not None:
        event_data["minute"] = event_data["clock_ms"] // 60_000
        event_data["second"] = (event_data["clock_ms"] % 60_000) // 1_000
    with transaction.atomic():
        match = _get_match_for_update(match_id)
        _require_lease(match, lease_token, judge_id)
        existing = MatchEvent.objects.filter(pk=event_data["id"]).first()
        if existing is None and event_data["client_seq"] is not None:
            existing = MatchEvent.objects.filter(
                match_id=match_id,
                device_id=event_data["device_id"],
                client_seq=event_data["client_seq"],
            ).first()
        if existing is not None:
            fields_match = (
                existing.match_id == match_id
                and existing.device_id == event_data["device_id"]
                and existing.client_seq == event_data["client_seq"]
                and existing.type == event_data["type"]
                and existing.entry_id == event_data["entry_id"]
                and existing.player_id == event_data["entry_player_id"]
                and existing.related_player_id == event_data["related_entry_player_id"]
                and existing.assistant_id == event_data.get("assistant_entry_player_id")
                and existing.goalkeeper_id == event_data.get("goalkeeper_entry_player_id")
                and existing.linked_event_id == event_data.get("linked_event_id")
                and existing.shot_outcome == event_data.get("shot_outcome")
                and existing.goal_kind == event_data.get("goal_kind")
                and existing.restart_kind == event_data.get("restart_kind")
                and existing.shootout_number == event_data.get("shootout_number")
                and existing.card_reason == event_data["reason_code"]
                and existing.reason_note == (event_data["reason_note"] or "")
                and existing.period == event_data["period"]
                and existing.clock_ms == event_data["clock_ms"]
                and existing.needs_review == event_data["needs_review"]
                and existing.minute == event_data["minute"]
                and existing.second == event_data["second"]
                and existing.client_created_at == event_data["client_created_at"]
                and existing.target_event_id == event_data["target_event_id"]
            )
            if not fields_match:
                raise ConflictError(
                    "Device sequence or event ID already exists with different data",
                    code="event_conflict",
                )
            _renew_lease(match)
            generated = list(MatchEvent.objects.filter(derived_from_event=existing).order_by("seq"))
            return _event_append_result(existing, match, generated_events=generated), False

        if match.status != Match.Status.LIVE:
            raise ConflictError("Events can only be added to a live match", code="match_not_live")
        target_event = validate_match_event(match, event_data)
        last_seq = MatchEvent.objects.filter(match=match).aggregate(value=Max("seq"))["value"] or 0
        event = MatchEvent.objects.create(
            id=event_data["id"],
            match=match,
            seq=last_seq + 1,
            device_id=event_data["device_id"],
            client_seq=event_data["client_seq"],
            type=event_data["type"],
            entry_id=event_data["entry_id"],
            player_id=event_data["entry_player_id"],
            related_player_id=event_data.get("related_entry_player_id"),
            assistant_id=event_data.get("assistant_entry_player_id"),
            goalkeeper_id=event_data.get("goalkeeper_entry_player_id"),
            linked_event_id=event_data.get("linked_event_id"),
            shot_outcome=event_data.get("shot_outcome"),
            goal_kind=event_data.get("goal_kind"),
            restart_kind=event_data.get("restart_kind"),
            shootout_number=event_data.get("shootout_number"),
            card_reason=event_data["reason_code"],
            reason_note=event_data["reason_note"] or "",
            period=event_data["period"],
            clock_ms=event_data["clock_ms"],
            minute=event_data["minute"],
            second=event_data["second"],
            client_created_at=event_data["client_created_at"],
            target_event_id=event_data["target_event_id"],
            needs_review=event_data["needs_review"],
            source=MatchEvent.Source.JUDGE,
        )
        if (
            event.type == MatchEvent.Type.VOID
            and target_event is not None
            and target_event.type == MatchEvent.Type.PENALTY_AWARDED
        ):
            generated_events.extend(void_linked_penalty_shots(match, target_event))
        if (
            event.type == MatchEvent.Type.VOID
            and target_event is not None
            and target_event.type == MatchEvent.Type.YELLOW
        ) or event.type == MatchEvent.Type.YELLOW:
            generated_events = reconcile_second_caution_dismissals(match)
        match.home_score, match.away_score = calculate_match_score(match)
        fields_to_update = ["home_score", "away_score"]
        if event.type == MatchEvent.Type.FINISH:
            match.status = Match.Status.FINISHED
            match.finished_at = timezone.now()
            fields_to_update.extend(["status", "finished_at"])
        match.save(update_fields=fields_to_update)
        _renew_lease(match)
        event.voided = False
        return _event_append_result(event, match, generated_events=generated_events), True


def _event_append_result(
    event: MatchEvent,
    match: Match,
    *,
    generated_events: list[MatchEvent] | None = None,
) -> dict[str, Any]:
    """Builds the stable append response envelope from persisted match state."""
    match.refresh_from_db(fields=["home_score", "away_score"])
    last_seq = (
        MatchEvent.objects.filter(match_id=match.id).aggregate(value=Max("seq"))["value"] or 0
    )
    if not hasattr(event, "voided"):
        event.voided = MatchEvent.objects.filter(
            type=MatchEvent.Type.VOID, target_event_id=event.id
        ).exists()
    return {
        "event": event,
        "generated_events": generated_events or [],
        "home_score": match.home_score,
        "away_score": match.away_score,
        "last_seq": last_seq,
    }


def append_match_events(
    match_id: int, judge_id: int, events_data: list[dict[str, Any]], lease_token: UUID
) -> tuple[dict[str, Any], bool]:
    """Appends a batch atomically and returns its event list and latest score."""
    results = []
    created_any = False
    with transaction.atomic():
        match = _get_match_for_update(match_id)
        _require_lease(match, lease_token, judge_id)
        for item in events_data:
            result, created = append_match_event(
                match_id, judge_id, {**item, "lease_token": lease_token}
            )
            results.append(result["event"])
            results.extend(result.get("generated_events", []))
            created_any = created_any or created
        match = _get_match_for_update(match_id)
        latest = (
            _event_append_result(results[-1], match)
            if results
            else {
                "home_score": match.home_score,
                "away_score": match.away_score,
                "last_seq": MatchEvent.objects.filter(match=match).aggregate(value=Max("seq"))[
                    "value"
                ]
                or 0,
            }
        )
        return {
            "items": results,
            "home_score": latest["home_score"],
            "away_score": latest["away_score"],
            "last_seq": latest["last_seq"],
        }, created_any


def confirm_match(match_id: int, judge_id: int, lease_token: UUID) -> Match:
    """Подтверждает завершённый матч при действующем lease-token."""
    with transaction.atomic():
        match = _get_match_for_update(match_id)
        _require_lease(match, lease_token, judge_id)
        if match.status == Match.Status.CONFIRMED:
            _renew_lease(match)
            return match
        if match.status != Match.Status.FINISHED:
            raise ConflictError("Only a finished match can be confirmed", code="match_not_finished")
        match.status = Match.Status.CONFIRMED
        match.confirmed_at = timezone.now()
        match.save(update_fields=["status", "confirmed_at"])
        _renew_lease(match)
        return match
