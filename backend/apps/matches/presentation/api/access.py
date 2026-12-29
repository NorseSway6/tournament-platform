from django.http import HttpRequest

from apps.identity_access.presentation.api.dependencies import AccessTokenAuth, actor_context
from apps.organizations.presentation.api.access import is_platform_admin
from apps.tournaments.presentation.api.access import (
    tournament_organizer_auth,
)
from bootstrap.container import can_view_match as can_view_match
from bootstrap.container import is_match_official, match_access


def _has_judge_role(request: HttpRequest, user) -> bool:
    """Проверяет, назначен ли пользователь хотя бы на один матч."""
    return is_platform_admin(user) or is_match_official(user)


judge_auth = AccessTokenAuth(
    permission_check=_has_judge_role,
    forbidden_message="Judge access is required",
)
organizer_auth = tournament_organizer_auth


def require_judge_match(request: HttpRequest, match_id: int) -> None:
    match_access.require_judge(actor_context(request), match_id)


def require_lease_takeover(request: HttpRequest, match_id: int) -> None:
    match_access.require_takeover(actor_context(request), match_id)


def require_organizer_match(request: HttpRequest, match_id: int) -> None:
    match_access.require_organizer(actor_context(request), match_id)
