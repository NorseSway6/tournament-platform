from apps.identity_access.domain.access import is_platform_admin
from apps.matches.models import Match
from apps.schedule.models import MatchOfficial
from apps.tournaments.infrastructure.db.access_queries import has_tournament_access


def is_match_official(user, match_id: int | None = None, *, referee_only: bool = False) -> bool:
    assignments = MatchOfficial.objects.filter(official=user)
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
