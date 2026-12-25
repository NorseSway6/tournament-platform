from django.http import HttpRequest
from ninja.errors import HttpError

from apps.identity_access.domain.access import is_platform_admin as is_platform_admin
from apps.identity_access.presentation.api.dependencies import AccessTokenAuth
from bootstrap.container import is_organization_organizer, organization_exists


def _has_organization_role(request: HttpRequest, user) -> bool:
    """Проверяет, есть ли у пользователя хотя бы одна область действия, связанная с организацией."""
    return is_platform_admin(user) or is_organization_organizer(user)


organization_organizer_auth = AccessTokenAuth(
    permission_check=_has_organization_role,
    forbidden_message="Organization organizer access is required",
)


def require_organizer_organization(request: HttpRequest, organization_id: int) -> None:
    """Проверяет область действия организации на предмет настроек и ресурсов уровня организации."""
    user = request.auth
    if is_platform_admin(user):
        return
    if is_organization_organizer(user, organization_id):
        return
    if not organization_exists(organization_id):
        raise HttpError(404, "Organization not found")
    raise HttpError(403, "Organizer access to this organization is required")


def require_organizer_organization_access(request: HttpRequest, organization_id: int) -> None:
    """Проверяет, имеет ли вызывающий членство в организации в качестве организатора."""
    require_organizer_organization(request, organization_id)
