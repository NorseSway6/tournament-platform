from typing import Any

from django.contrib.auth import get_user_model

from apps.common.errors import (
    NotFoundError,
)
from apps.registrations.models import TournamentEntry
from apps.schedule.models import MatchOfficial, Venue
from apps.tournaments.infrastructure.db.models import Group, Round, Stage, Tournament


def list_available_judges(organization_id: int) -> list[dict[str, Any]]:
    """Возвращает активных судей, назначенных в пул выбранной организации."""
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


class DjangoPlanningReader:
    def tournament_organization(self, tournament_id):
        return (
            Tournament.objects.filter(pk=tournament_id)
            .values_list("organization_id", flat=True)
            .first()
        )

    def stage_exists(self, tournament_id, stage_id):
        return Stage.objects.filter(pk=stage_id, tournament_id=tournament_id).exists()

    def round_exists(self, stage_id, round_id):
        return Round.objects.filter(pk=round_id, stage_id=stage_id).exists()

    def group_exists(self, stage_id, group_id):
        return Group.objects.filter(pk=group_id, stage_id=stage_id).exists()

    def accepted_entries(self, tournament_id, ids):
        return set(
            TournamentEntry.objects.filter(
                tournament_id=tournament_id, status=TournamentEntry.Status.ACCEPTED, pk__in=ids
            ).values_list("id", flat=True)
        )

    def venue_exists(self, organization_id, venue_id):
        return Venue.objects.filter(pk=venue_id, organization_id=organization_id).exists()

    def active_officials(self, ids):
        return {
            user.pk: user.display_name or user.get_full_name() or user.username
            for user in get_user_model().objects.filter(pk__in=ids, is_active=True)
        }

    def referee_pool(self, organization_id, ids):
        from apps.organizations.models import OrganizationMember

        return set(
            OrganizationMember.objects.filter(
                organization_id=organization_id,
                role=OrganizationMember.Role.REFEREE,
                user_id__in=ids,
            ).values_list("user_id", flat=True)
        )

    def save_officials(self, match_id, officials):
        MatchOfficial.objects.filter(match_id=match_id).delete()
        MatchOfficial.objects.bulk_create(
            [
                MatchOfficial(match_id=match_id, official_id=item["official_id"], role=item["role"])
                for item in officials
            ]
        )
