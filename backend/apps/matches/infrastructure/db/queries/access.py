from django.db.models import Exists, OuterRef

from apps.identity_access.application.actor import ActorContext
from apps.identity_access.domain.access import is_platform_admin
from apps.matches.application.access import MatchPermissions
from apps.matches.models import Match
from apps.organizations.models import OrganizationMember
from apps.schedule.models import MatchOfficial
from apps.tournaments.infrastructure.db.queries.access import has_tournament_access
from apps.tournaments.models import TournamentMember


def is_match_official(user, match_id: int | None = None, *, referee_only: bool = False) -> bool:
    assignments = MatchOfficial.objects.filter(official_id=user.pk)
    if match_id is not None:
        assignments = assignments.filter(match_id=match_id)
    if referee_only:
        assignments = assignments.filter(role=MatchOfficial.Role.REFEREE)
    return assignments.exists()


def match_by_id(match_id):
    return Match.objects.select_related("tournament").filter(pk=match_id).first()


def can_view_match(user, match) -> bool:
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    return bool(
        is_platform_admin(user)
        or has_tournament_access(user, match.tournament)
        or is_match_official(user, match.pk)
    )


def match_permissions(actor: ActorContext, match_id: int) -> MatchPermissions | None:
    rows = Match.objects.filter(pk=match_id)
    if actor.is_platform_admin:
        return MatchPermissions(True, True, True) if rows.exists() else None
    officials = MatchOfficial.objects.filter(match_id=OuterRef("pk"), official_id=actor.user_id)
    row = (
        rows.annotate(
            judge=Exists(officials),
            main_referee=Exists(officials.filter(role=MatchOfficial.Role.REFEREE)),
            organization_organizer=Exists(
                OrganizationMember.objects.filter(
                    organization_id=OuterRef("tournament__organization_id"),
                    user_id=actor.user_id,
                    role=OrganizationMember.Role.ORGANIZER,
                )
            ),
            tournament_organizer=Exists(
                TournamentMember.objects.filter(
                    tournament_id=OuterRef("tournament_id"),
                    user_id=actor.user_id,
                    role=TournamentMember.Role.ORGANIZER,
                )
            ),
        )
        .values_list("judge", "main_referee", "organization_organizer", "tournament_organizer")
        .first()
    )
    if row is None:
        return None
    judge, main_referee, organization_organizer, tournament_organizer = row
    return MatchPermissions(judge, organization_organizer or tournament_organizer, main_referee)
