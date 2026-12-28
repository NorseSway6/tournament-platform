from django.http import HttpRequest

from apps.identity_access.presentation.api.dependencies import AccessTokenAuth, actor_context
from apps.organizations.presentation.api.access import is_platform_admin
from bootstrap.container import (
    is_organization_organizer,
    is_tournament_organizer,
    organization_access,
    tournament_access,
)


def _has_tournament_organizer_role(request: HttpRequest, user) -> bool:
    """Проверяет наличие области действия для какой-либо организации или организатора турнира."""
    return (
        is_platform_admin(user) or is_organization_organizer(user) or is_tournament_organizer(user)
    )


tournament_organizer_auth = AccessTokenAuth(
    permission_check=_has_tournament_organizer_role,
    forbidden_message="Organizer access is required",
)


def require_organizer_organization_access(request: HttpRequest, organization_id: int) -> None:
    organization_access.require(actor_context(request), organization_id, require_exists=True)


def require_organizer_tournament(request: HttpRequest, tournament_id: int) -> None:
    tournament_access.require_tournament(actor_context(request), tournament_id)


def require_organizer_stage(request: HttpRequest, stage_id: int) -> None:
    tournament_access.require_stage(actor_context(request), stage_id)


def require_organizer_group(request: HttpRequest, group_id: int) -> None:
    tournament_access.require_group(actor_context(request), group_id)


def require_organizer_round(request: HttpRequest, round_id: int) -> None:
    tournament_access.require_round(actor_context(request), round_id)
