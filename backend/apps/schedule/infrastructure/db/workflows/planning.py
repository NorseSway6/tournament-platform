from datetime import timedelta
from typing import Any

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.common.errors import (
    ConflictError,
    DomainValidationError,
    NotFoundError,
)
from apps.matches.infrastructure.db.match_lookup import (
    _owned_match as _owned_match,
)
from apps.matches.infrastructure.db.models import Match
from apps.registrations.models import TournamentEntry
from apps.schedule.models import MatchOfficial
from apps.tournaments.infrastructure.db.models import Group, Round, Stage, Tournament


def list_available_judges(organization_id: int) -> list[dict[str, Any]]:
    """Returns active referees assigned to the selected organization's pool."""
    from apps.organizations.infrastructure.db.models import Organization, OrganizationMember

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
        from apps.organizations.infrastructure.db.models import OrganizationMember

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
