from datetime import timedelta
from typing import Any

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone

from apps.common.errors import (
    ConflictError,
    DomainValidationError,
    ForbiddenError,
    NotFoundError,
)
from apps.matches.card_reasons import reason_options
from apps.matches.models import (
    Match,
    MatchEvent,
    MatchLineup,
    MatchOfficial,
    ProtocolCorrectionAudit,
    Venue,
)
from apps.matches.services.lineups import APPLIED_LINEUP_STATUSES
from apps.matches.services.protocol import (
    LEASE_FIELDS,
    calculate_match_score,
    reconcile_second_caution_dismissals,
    validate_card_event,
    validate_match_event,
    validate_player_event_fields,
    void_linked_penalty_shots,
)
from apps.teams.models import EntryPlayer, TournamentEntry
from apps.teams.services.photos import public_player_photo_url
from apps.tournaments.models import Group, Round, Stage, Tournament


def list_organizer_venues(organization_id: int) -> list[Venue]:
    """Returns venues belonging to the selected organization."""
    from apps.organizations.models import Organization

    if not Organization.objects.filter(pk=organization_id).exists():
        raise NotFoundError("Organization not found")
    return list(Venue.objects.filter(organization_id=organization_id).order_by("name", "id"))


def create_organizer_venue(organization_id: int, data: dict[str, Any]) -> Venue:
    """Creates a venue in the selected organization."""
    from apps.organizations.models import Organization

    if not Organization.objects.filter(pk=organization_id).exists():
        raise NotFoundError("Organization not found")
    data = {**data, "name": data["name"].strip()}
    if not data["name"]:
        raise DomainValidationError("Venue name cannot be empty")
    try:
        return Venue.objects.create(organization_id=organization_id, **data)
    except IntegrityError as error:
        raise ConflictError("Venue name already exists", code="venue_name_taken") from error


def _organizer_venue(organization_id: int, venue_id: int) -> Venue:
    """Loads a venue only within the selected organization."""
    venue = Venue.objects.filter(pk=venue_id, organization_id=organization_id).first()
    if venue is None:
        if not Venue.objects.filter(pk=venue_id).exists():
            raise NotFoundError("Venue not found")
        raise ForbiddenError("Venue is outside the organizer scope")
    return venue


def get_organizer_venue(organization_id: int, venue_id: int) -> Venue:
    """Returns one venue in the selected organization's scope."""
    return _organizer_venue(organization_id, venue_id)


def update_organizer_venue(organization_id: int, venue_id: int, changes: dict[str, Any]) -> Venue:
    """Updates an organizer-owned venue."""
    venue = _organizer_venue(organization_id, venue_id)
    if not changes:
        raise DomainValidationError("At least one field must be provided")
    if "name" in changes:
        changes["name"] = changes["name"].strip()
        if not changes["name"]:
            raise DomainValidationError("Venue name cannot be empty")
    for field, value in changes.items():
        setattr(venue, field, value)
    try:
        venue.save(update_fields=list(changes))
    except IntegrityError as error:
        raise ConflictError("Venue name already exists", code="venue_name_taken") from error
    return venue


def delete_organizer_venue(organization_id: int, venue_id: int) -> None:
    """Deletes an organizer-owned venue; referencing matches lose the optional venue."""
    _organizer_venue(organization_id, venue_id).delete()


def list_available_judges(organization_id: int) -> list[dict[str, Any]]:
    """Returns active referees assigned to the selected organization's pool."""
    from apps.organizations.models import Organization, OrganizationMember

    if not Organization.objects.filter(pk=organization_id).exists():
        raise NotFoundError("Organization not found")
    memberships = (
        OrganizationMember.objects.filter(
            organization_id=organization_id,
            role=OrganizationMember.Role.REFEREE,
            user__is_active=True,
        )
        .select_related("user")
        .order_by(
            "user__display_name",
            "user__last_name",
            "user__first_name",
            "user__id",
        )
    )
    return [
        {
            "id": membership.user_id,
            "name": membership.user.display_name
            or membership.user.get_full_name()
            or membership.user.username,
        }
        for membership in memberships
    ]


def _player_display_name(player) -> str:
    """Собирает публичное имя игрока для протокола."""
    return " ".join(
        part for part in (player.last_name, player.first_name, player.middle_name) if part
    )


def _judge_player_payload(
    entry_player, *, number: int, is_starter: bool | None, role: str | None
) -> dict[str, Any]:
    """Формирует игрока состава в едином формате для заявки и ростера."""
    return {
        "entry_player_id": entry_player.id,
        "player_id": entry_player.player_id,
        "name": _player_display_name(entry_player.player),
        "number": number,
        "is_starter": is_starter,
        "role": role,
        "photo_url": public_player_photo_url(entry_player.player),
    }


def get_match_lineups_for_judge(match_id: int) -> dict[str, Any]:
    """Returns both participant entries and their lineups or tournament rosters."""
    match = (
        Match.objects.filter(pk=match_id)
        .select_related("home_entry__team", "away_entry__team", "tournament")
        .first()
    )
    if match is None:
        raise NotFoundError("Match not found")
    lineups = {
        lineup.entry_id: lineup
        for lineup in MatchLineup.objects.filter(match=match).prefetch_related(
            "players__entry_player__player"
        )
    }
    items = []
    for entry in (match.home_entry, match.away_entry):
        if entry is None:
            continue
        lineup = lineups.get(entry.id)
        applied_lineup = (
            lineup if lineup is not None and lineup.status in APPLIED_LINEUP_STATUSES else None
        )
        if applied_lineup is not None:
            players = [
                _judge_player_payload(
                    slot.entry_player,
                    number=slot.number_snapshot,
                    is_starter=slot.is_starter,
                    role=slot.role,
                )
                for slot in applied_lineup.players.all().order_by("number_snapshot", "id")
            ]
        else:
            players = [
                _judge_player_payload(
                    entry_player,
                    number=entry_player.number,
                    is_starter=None,
                    role=None,
                )
                for entry_player in EntryPlayer.objects.filter(
                    entry=entry, status=EntryPlayer.Status.ACTIVE
                )
                .select_related("player")
                .order_by("number", "id")
            ]
        items.append(
            {
                "entry_id": entry.id,
                "team_id": entry.team_id,
                "team_name": entry.team.name,
                "lineup_id": lineup.id if lineup else None,
                "status": lineup.status if lineup else None,
                "comment": lineup.comment if lineup else "",
                "reject_reason": lineup.reject_reason if lineup else "",
                "players": players,
            }
        )
    return {
        "match_id": match.id,
        "items": items,
        "card_reason_options": reason_options(match.tournament.regulation, enabled_only=True),
    }


def decide_organizer_match_lineup(
    lineup_id: int, status: str, reject_reason: str = ""
) -> MatchLineup:
    """Accepts or rejects a submitted lineup in an organizer-owned match."""
    if status not in (MatchLineup.Status.ACCEPTED, MatchLineup.Status.REJECTED):
        raise DomainValidationError("Lineup decision must be accepted or rejected")
    lineup = MatchLineup.objects.select_related("match__tournament").filter(pk=lineup_id).first()
    if lineup is None:
        raise NotFoundError("Lineup not found")
    if lineup.status not in (MatchLineup.Status.SUBMITTED, status):
        raise ConflictError("Only submitted lineups can be decided", code="lineup_not_submitted")
    if status == MatchLineup.Status.REJECTED and not reject_reason.strip():
        raise DomainValidationError("reject_reason is required when rejecting a lineup")
    lineup.status = status
    lineup.reject_reason = reject_reason.strip() if status == MatchLineup.Status.REJECTED else ""
    lineup.save(update_fields=["status", "reject_reason"])
    return lineup


def _owned_match(match_id: int, *, lock: bool = False) -> Match:
    """Loads a match by ID; request identity scoping is pending authentication."""
    queryset = Match.objects.select_related("tournament", "stage", "round", "venue")
    if lock:
        queryset = queryset.select_for_update(of=("self",))
    match = queryset.filter(pk=match_id).first()
    if match is None:
        raise NotFoundError("Match not found")
    return match


def _validate_entries(tournament_id: int, home_entry_id: int, away_entry_id: int) -> None:
    """Проверяет, что обе разные команды приняты в этот турнир."""
    if home_entry_id == away_entry_id:
        raise DomainValidationError("Home and away entries must be different")
    accepted_ids = set(
        TournamentEntry.objects.filter(
            tournament_id=tournament_id,
            status=TournamentEntry.Status.ACCEPTED,
            pk__in=[home_entry_id, away_entry_id],
        ).values_list("pk", flat=True)
    )
    if accepted_ids != {home_entry_id, away_entry_id}:
        raise DomainValidationError(
            "home_entry_id and away_entry_id must reference two distinct accepted "
            "entries in this tournament (use TournamentEntry IDs, not Team IDs)",
        )


def create_organizer_match(tournament_id: int, data: dict[str, Any]) -> Match:
    """Создаёт запланированный матч с проверенными этапом и участниками."""
    tournament = Tournament.objects.filter(pk=tournament_id).first()
    if tournament is None:
        raise NotFoundError("Tournament not found")

    stage = Stage.objects.filter(pk=data["stage_id"], tournament=tournament).first()
    if stage is None:
        raise DomainValidationError("Stage must belong to the tournament")
    round_id = data.get("round_id")
    if round_id is not None and not Round.objects.filter(pk=round_id, stage=stage).exists():
        raise DomainValidationError("Round must belong to the selected stage")
    group_id = data.get("group_id")
    if group_id is not None and not Group.objects.filter(pk=group_id, stage=stage).exists():
        raise DomainValidationError("Group must belong to the selected stage")
    _validate_entries(tournament.id, data["home_entry_id"], data["away_entry_id"])

    venue_id = data.get("venue_id")
    if venue_id is not None and not tournament.organization.venues.filter(pk=venue_id).exists():
        raise DomainValidationError("Venue must belong to the tournament organization")

    match = Match(
        tournament=tournament,
        stage=stage,
        round_id=round_id,
        group_id=group_id,
        home_entry_id=data["home_entry_id"],
        away_entry_id=data["away_entry_id"],
        venue_id=venue_id,
        scheduled_at=data["scheduled_at"],
        duration_min=data["duration_min"],
        status=Match.Status.SCHEDULED,
    )
    match.scheduled_end = match.scheduled_at + timedelta(minutes=match.duration_min)
    try:
        match.full_clean()
        match.save()
    except ValidationError as error:
        raise DomainValidationError("Match validation failed", validation_error=error) from error
    return match


def reschedule_organizer_match(match_id: int, changes: dict[str, Any]) -> Match:
    """Переносит будущий матч и при необходимости меняет площадку."""
    with transaction.atomic():
        match = _owned_match(match_id, lock=True)
        if match.status not in (
            Match.Status.SCHEDULED,
            Match.Status.LINEUPS_OPEN,
            Match.Status.POSTPONED,
        ):
            raise ConflictError(
                "Only scheduled or postponed matches can be moved", code="match_not_movable"
            )
        if (
            "venue_id" in changes
            and changes["venue_id"] is not None
            and not match.tournament.organization.venues.filter(pk=changes["venue_id"]).exists()
        ):
            raise DomainValidationError("Venue must belong to the tournament organization")
        if "scheduled_at" in changes:
            match.scheduled_at = changes["scheduled_at"]
        if "venue_id" in changes:
            match.venue_id = changes["venue_id"]
        if match.status == Match.Status.POSTPONED:
            match.status = Match.Status.SCHEDULED
        match.save(update_fields=["scheduled_at", "venue", "status"])
        return match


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


def replace_match_officials(match_id: int, officials: list[dict[str, Any]]) -> dict:
    """Полностью заменяет список официальных лиц матча."""
    with transaction.atomic():
        match = _owned_match(match_id, lock=True)
        if match.status not in (Match.Status.SCHEDULED, Match.Status.LINEUPS_OPEN):
            raise ConflictError(
                "Officials can only be changed before the match starts", code="officials_locked"
            )
        official_ids = [item["official_id"] for item in officials]
        if len(official_ids) != len(set(official_ids)):
            raise DomainValidationError("An official can only be assigned once per match")
        user_model = get_user_model()
        users = {
            user.pk: user for user in user_model.objects.filter(pk__in=official_ids, is_active=True)
        }
        if len(users) != len(official_ids):
            raise DomainValidationError("Every official_id must belong to an active user")
        from apps.organizations.models import OrganizationMember

        pool_ids = set(
            OrganizationMember.objects.filter(
                organization_id=match.tournament.organization_id,
                role=OrganizationMember.Role.REFEREE,
                user_id__in=official_ids,
            ).values_list("user_id", flat=True)
        )
        if pool_ids != set(official_ids):
            raise DomainValidationError(
                "Every official must belong to the organization's referee pool"
            )

        MatchOfficial.objects.filter(match=match).delete()
        MatchOfficial.objects.bulk_create(
            [
                MatchOfficial(
                    match=match,
                    official=users[item["official_id"]],
                    role=item["role"],
                )
                for item in officials
            ]
        )
        return {
            "match_id": match.id,
            "officials": [
                {
                    "official_id": item["official_id"],
                    "name": users[item["official_id"]].display_name
                    or users[item["official_id"]].get_full_name()
                    or users[item["official_id"]].username,
                    "role": item["role"],
                }
                for item in officials
            ],
        }


def correct_organizer_match_event(
    match_id: int,
    actor_user_id: int,
    event_id: Any,
    action: str,
    replacement: dict[str, Any] | None,
    reason: str,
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
        ProtocolCorrectionAudit.objects.create(
            match=match,
            target_event=target,
            void_event=void_event,
            replacement_event=replacement_event,
            organization_id=match.tournament.organization_id,
            actor_reference=f"user:{actor_user_id}",
            reason=reason,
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
