from typing import Any

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.audit.application.public import CorrectionRecord, CorrectionWriter
from apps.common.errors import (
    ConflictError,
    DomainValidationError,
    NotFoundError,
)
from apps.matches.infrastructure.db.match_lookup import (
    _owned_match as _owned_match,
)
from apps.matches.infrastructure.db.models import (
    Match,
    MatchEvent,
)
from apps.matches.infrastructure.db.workflows.protocol import (
    LEASE_FIELDS,
    calculate_match_score,
    reconcile_second_caution_dismissals,
    validate_card_event,
    validate_match_event,
    validate_player_event_fields,
    void_linked_penalty_shots,
)
from apps.registrations.models import EntryPlayer


def _clear_match_lease(match: Match) -> None:
    """Снимает аренду при переходе матча в терминальный статус."""
    match.lease_token = None
    match.lease_judge = None
    match.lease_expires_at = None


def cancel_organizer_match(match_id: int) -> Match:
    """Cancels a match that has not been finalised yet."""
    with transaction.atomic():
        match = _owned_match(match_id, lock=True)
        if match.status not in (
            Match.Status.SCHEDULED,
            Match.Status.LINEUPS_OPEN,
            Match.Status.LIVE,
        ):
            raise ConflictError(
                "Only scheduled, lineups-open, or live matches can be cancelled",
                code="match_status_invalid",
            )
        match.status = Match.Status.CANCELLED
        _clear_match_lease(match)
        match.save(update_fields=["status", *LEASE_FIELDS])
        return match


def open_organizer_match_lineups(match_id: int) -> Match:
    """Opens lineup submission for a scheduled or postponed match."""
    with transaction.atomic():
        match = _owned_match(match_id, lock=True)
        if match.status == Match.Status.LINEUPS_OPEN:
            return match
        if match.status not in (Match.Status.SCHEDULED, Match.Status.POSTPONED):
            raise ConflictError(
                "Only scheduled or postponed matches can open lineups",
                code="match_status_invalid",
            )
        match.status = Match.Status.LINEUPS_OPEN
        match.save(update_fields=["status"])
        return match


def postpone_organizer_match(match_id: int) -> Match:
    """Moves a scheduled match into the postponed state."""
    with transaction.atomic():
        match = _owned_match(match_id, lock=True)
        if match.status not in (Match.Status.SCHEDULED, Match.Status.LINEUPS_OPEN):
            raise ConflictError(
                "Only scheduled or lineups-open matches can be postponed",
                code="match_status_invalid",
            )
        match.status = Match.Status.POSTPONED
        _clear_match_lease(match)
        match.save(update_fields=["status", *LEASE_FIELDS])
        return match


def set_organizer_match_technical_result(
    match_id: int,
    home_score: int,
    away_score: int,
    result_type: str,
) -> Match:
    """Applies an organizer technical result to a not-yet-confirmed match."""
    if result_type not in (
        Match.ResultType.TECH_WIN_HOME,
        Match.ResultType.TECH_WIN_AWAY,
        Match.ResultType.WALKOVER,
    ):
        raise DomainValidationError("result_type must be tech_win_home, tech_win_away, or walkover")
    with transaction.atomic():
        match = _owned_match(match_id, lock=True)
        if match.status not in (
            Match.Status.SCHEDULED,
            Match.Status.LINEUPS_OPEN,
            Match.Status.LIVE,
            Match.Status.POSTPONED,
        ):
            raise ConflictError(
                "Technical result cannot be applied in the current match status",
                code="match_status_invalid",
            )
        match.status = Match.Status.TECHNICAL
        match.result_type = result_type
        match.home_score = home_score
        match.away_score = away_score
        match.finished_at = timezone.now()
        _clear_match_lease(match)
        match.save(
            update_fields=[
                "status",
                "result_type",
                "home_score",
                "away_score",
                "finished_at",
                *LEASE_FIELDS,
            ]
        )
        return match


def close_organizer_live_match(match_id: int, home_score: int, away_score: int) -> Match:
    """Lets an organizer finish a live match when the judge cannot do it."""
    with transaction.atomic():
        match = _owned_match(match_id, lock=True)
        if match.status != Match.Status.LIVE:
            raise ConflictError(
                "Only a live match can be closed by an organizer",
                code="match_status_invalid",
            )
        match.status = Match.Status.FINISHED
        match.result_type = Match.ResultType.PLAYED
        match.home_score = home_score
        match.away_score = away_score
        match.finished_at = timezone.now()
        _clear_match_lease(match)
        match.save(
            update_fields=[
                "status",
                "result_type",
                "home_score",
                "away_score",
                "finished_at",
                *LEASE_FIELDS,
            ]
        )
        return match


def correct_organizer_match_event(
    match_id: int,
    actor_user_id: int,
    event_id: Any,
    action: str,
    replacement: dict[str, Any] | None,
    reason: str,
    *,
    correction_writer: CorrectionWriter,
) -> dict:
    """Audits a reasoned correction while preserving the append-only protocol."""
    reason = reason.strip()
    if not reason:
        raise DomainValidationError("A correction reason is required")
    if action not in ("void", "replace"):
        raise DomainValidationError("action must be void or replace")
    if (action == "replace") != (replacement is not None):
        raise DomainValidationError("replacement is required only for action=replace")

    with transaction.atomic():
        match = _owned_match(match_id, lock=True)
        if match.home_entry_id is None or match.away_entry_id is None:
            raise ConflictError(
                "Both match participants must be assigned", code="participants_missing"
            )
        target = MatchEvent.objects.filter(pk=event_id, match=match).first()
        if target is None:
            exists = MatchEvent.objects.filter(pk=event_id).exists()
            if exists:
                raise NotFoundError("Event belongs to another match")
            raise NotFoundError("Event not found")
        if target.type in (MatchEvent.Type.VOID, MatchEvent.Type.REVIEW_OK):
            raise ConflictError(
                "Only original protocol events can be corrected", code="event_not_original"
            )
        if target.derived_from_event_id is not None:
            raise ConflictError(
                "A generated dismissal can only be corrected by correcting its caution",
                code="derived_event_correction_forbidden",
            )
        if MatchEvent.objects.filter(
            match=match, type=MatchEvent.Type.VOID, target_event=target
        ).exists():
            raise ConflictError("Event has already been voided", code="event_voided")

        if replacement is not None:
            replacement = dict(replacement)
            if replacement.get("clock_ms") is None and (
                replacement.get("minute") is not None or replacement.get("second") is not None
            ):
                replacement["clock_ms"] = (replacement.get("minute") or 0) * 60_000 + (
                    replacement.get("second") or 0
                ) * 1_000
            if replacement.get("clock_ms") is not None:
                replacement["minute"] = replacement["clock_ms"] // 60_000
                replacement["second"] = (replacement["clock_ms"] % 60_000) // 1_000
            entry_id = replacement.get("entry_id")
            player_id = replacement.get("entry_player_id")
            related_player_id = replacement.get("related_entry_player_id")
            participant_ids = {match.home_entry_id, match.away_entry_id}
            if entry_id is not None and entry_id not in participant_ids:
                raise DomainValidationError("Event entry must be a match participant")
            validate_player_event_fields(replacement["type"], entry_id, player_id)
            ignored_card_ids = {target.id}
            if target.type == MatchEvent.Type.YELLOW:
                ignored_card_ids.update(
                    MatchEvent.objects.filter(
                        match=match,
                        type=MatchEvent.Type.RED,
                        entry_id=target.entry_id,
                        player_id=target.player_id,
                        derived_from_event__isnull=False,
                    ).values_list("id", flat=True)
                )
            validate_card_event(match, replacement, ignored_event_ids=ignored_card_ids)
            if player_id is not None and (
                entry_id is None
                or not EntryPlayer.objects.filter(pk=player_id, entry_id=entry_id).exists()
            ):
                raise DomainValidationError("entry_player_id must belong to entry_id")
            if replacement["type"] == MatchEvent.Type.SUBSTITUTION:
                if player_id is None or related_player_id is None or player_id == related_player_id:
                    raise DomainValidationError("Substitution requires two different players")
                if not EntryPlayer.objects.filter(pk=related_player_id, entry_id=entry_id).exists():
                    raise DomainValidationError("related_entry_player_id must belong to entry_id")
            if replacement["type"] not in (
                MatchEvent.Type.YELLOW,
                MatchEvent.Type.RED,
                MatchEvent.Type.SUBSTITUTION,
            ):
                validate_match_event(
                    match,
                    {
                        **replacement,
                        "target_event_id": None,
                        "related_entry_player_id": related_player_id,
                        "assistant_entry_player_id": replacement.get("assistant_entry_player_id"),
                        "goalkeeper_entry_player_id": replacement.get("goalkeeper_entry_player_id"),
                        "linked_event_id": replacement.get("linked_event_id"),
                        "shot_outcome": replacement.get("shot_outcome"),
                        "goal_kind": replacement.get("goal_kind"),
                        "restart_kind": replacement.get("restart_kind"),
                        "shootout_number": replacement.get("shootout_number"),
                    },
                )

        last_seq = MatchEvent.objects.filter(match=match).aggregate(value=Max("seq"))["value"] or 0
        void_event = MatchEvent.objects.create(
            match=match,
            seq=last_seq + 1,
            type=MatchEvent.Type.VOID,
            target_event=target,
            source=MatchEvent.Source.ORGANIZER,
        )
        generated_events = []
        if target.type == MatchEvent.Type.PENALTY_AWARDED:
            generated_events.extend(void_linked_penalty_shots(match, target))
        replacement_event = None
        if replacement is not None:
            replacement_seq = (
                MatchEvent.objects.filter(match=match).aggregate(value=Max("seq"))["value"] or 0
            ) + 1
            replacement_event = MatchEvent.objects.create(
                match=match,
                seq=replacement_seq,
                type=replacement["type"],
                entry_id=replacement.get("entry_id"),
                player_id=replacement.get("entry_player_id"),
                related_player_id=replacement.get("related_entry_player_id"),
                assistant_id=replacement.get("assistant_entry_player_id"),
                goalkeeper_id=replacement.get("goalkeeper_entry_player_id"),
                linked_event_id=replacement.get("linked_event_id"),
                shot_outcome=replacement.get("shot_outcome"),
                goal_kind=replacement.get("goal_kind"),
                restart_kind=replacement.get("restart_kind"),
                shootout_number=replacement.get("shootout_number"),
                card_reason=replacement.get("reason_code"),
                reason_note=replacement.get("reason_note") or "",
                period=replacement.get("period"),
                clock_ms=replacement.get("clock_ms"),
                minute=replacement.get("minute"),
                second=replacement.get("second"),
                source=MatchEvent.Source.ORGANIZER,
            )
        if target.type in (MatchEvent.Type.YELLOW, MatchEvent.Type.RED) or (
            replacement is not None
            and replacement["type"] in (MatchEvent.Type.YELLOW, MatchEvent.Type.RED)
        ):
            generated_events = reconcile_second_caution_dismissals(match)
        correction_writer.record(
            CorrectionRecord(
                match_id=match.id,
                target_event_id=target.id,
                void_event_id=void_event.id,
                replacement_event_id=replacement_event.id if replacement_event else None,
                organization_id=match.tournament.organization_id,
                actor_user_id=actor_user_id,
                reason=reason,
            )
        )

        match.home_score, match.away_score = calculate_match_score(match)
        update_fields = ["home_score", "away_score"]
        if target.type == MatchEvent.Type.FINISH or (
            replacement is not None and replacement["type"] == MatchEvent.Type.FINISH
        ):
            if replacement is not None and replacement["type"] == MatchEvent.Type.FINISH:
                match.status = (
                    Match.Status.CONFIRMED
                    if match.status == Match.Status.CONFIRMED
                    else Match.Status.FINISHED
                )
                match.finished_at = match.finished_at or timezone.now()
            else:
                match.status = Match.Status.LIVE
                match.finished_at = None
                match.confirmed_at = None
                update_fields.append("confirmed_at")
            update_fields.extend(["status", "finished_at"])
        match.save(update_fields=update_fields)

        if replacement_event is not None:
            replacement_event = MatchEvent.objects.select_related("player__player").get(
                pk=replacement_event.pk
            )
        return {
            "match_id": match.id,
            "voided_event_id": str(target.id),
            "replacement_event": replacement_event,
            "generated_events": generated_events,
            "home_score": match.home_score,
            "away_score": match.away_score,
            "status": match.status,
            "reason": reason,
        }
