from django.http import HttpRequest
from ninja.errors import HttpError

from apps.identity_access.presentation.api.dependencies import AccessTokenAuth
from apps.organizations.presentation.api.access import is_platform_admin
from apps.tournaments.presentation.api.access import (
    has_tournament_access,
    tournament_organizer_auth,
)
from bootstrap.container import can_view_match as can_view_match
from bootstrap.container import is_match_official, match_by_id


def _has_judge_role(request: HttpRequest, user) -> bool:
    """Проверяет, назначен ли пользователь хотя бы на один матч."""
    return is_platform_admin(user) or is_match_official(user)


judge_auth = AccessTokenAuth(
    permission_check=_has_judge_role,
    forbidden_message="Judge access is required",
)
organizer_auth = tournament_organizer_auth


def require_judge_match(request: HttpRequest, match_id: int) -> None:
    """Требуется официальное назначение на запрашиваемый матч."""
    match = match_by_id(match_id)
    if match is None:
        raise HttpError(404, "Match not found")
    if is_platform_admin(request.auth) or is_match_official(request.auth, match_id):
        return
    raise HttpError(403, "Judge assignment to this match is required")


def require_lease_takeover(request: HttpRequest, match_id: int) -> None:
    """Перехват управления разрешён только главному судье или организатору турнира."""
    match = match_by_id(match_id)
    if match is None:
        raise HttpError(404, "Match not found")
    if has_tournament_access(request.auth, match.tournament):
        return
    if is_match_official(request.auth, match_id, referee_only=True):
        return
    raise HttpError(
        403,
        "Only the main referee or a tournament organizer can take over the lease",
    )


def require_organizer_match(request: HttpRequest, match_id: int) -> None:
    """Проверяет разрешение организатора, унаследованное от турнира, к которому относится матч."""
    match = match_by_id(match_id)
    if match is None:
        raise HttpError(404, "Match not found")
    if not has_tournament_access(request.auth, match.tournament):
        raise HttpError(403, "Organizer access to this match is required")
