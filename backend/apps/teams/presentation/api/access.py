from django.http import HttpRequest

from apps.identity_access.presentation.api.dependencies import AccessTokenAuth
from apps.organizations.presentation.api.access import is_platform_admin
from bootstrap.container import has_captain_team


def _has_captain_role(request: HttpRequest, user) -> bool:
    """Проверяет, является ли пользователь капитаном хотя бы одной команды."""
    return is_platform_admin(user) or has_captain_team(user)


captain_auth = AccessTokenAuth(
    permission_check=_has_captain_role,
    forbidden_message="Captain access is required",
)
