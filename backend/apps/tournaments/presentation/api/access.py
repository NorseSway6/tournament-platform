from django.http import HttpRequest
from ninja.errors import HttpError

from apps.identity_access.presentation.api.dependencies import AccessTokenAuth
from apps.organizations.presentation.api.access import is_platform_admin
from bootstrap.container import (
    group_by_id,
    is_organization_organizer,
    is_tournament_organizer,
    organization_exists,
    round_by_id,
    stage_by_id,
    tournament_by_id,
)
from bootstrap.container import has_tournament_access as has_tournament_access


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
    """Проверяет область действия организации перед выводом списка её турниров или созданием новых турниров."""

    if not organization_exists(organization_id):
        raise HttpError(404, "Organization not found")
    if is_platform_admin(request.auth) or is_organization_organizer(request.auth, organization_id):
        return
    raise HttpError(403, "Organizer access to this organization is required")


def require_organizer_tournament(request: HttpRequest, tournament_id: int) -> None:
    """Проверяет доступ к турниру с учетом разрешений организации, наследуемых на нижестоящие уровни."""
    tournament = tournament_by_id(tournament_id)
    if tournament is None:
        raise HttpError(404, "Tournament not found")
    if not has_tournament_access(request.auth, tournament):
        raise HttpError(403, "Organizer access to this tournament is required")


def require_organizer_stage(request: HttpRequest, stage_id: int) -> None:
    """Проверяет этап через связанный с ним турнир."""
    stage = stage_by_id(stage_id)
    if stage is None:
        raise HttpError(404, "Stage not found")
    require_organizer_tournament(request, stage.tournament_id)


def require_organizer_group(request: HttpRequest, group_id: int) -> None:
    """Проверяет группу через её родительский этап и турнир."""
    group = group_by_id(group_id)
    if group is None:
        raise HttpError(404, "Group not found")
    require_organizer_stage(request, group.stage_id)


def require_organizer_round(request: HttpRequest, round_id: int) -> None:
    """Проверяет раунд через связанный с ним этап и турнир."""
    round_obj = round_by_id(round_id)
    if round_obj is None:
        raise HttpError(404, "Round not found")
    require_organizer_stage(request, round_obj.stage_id)
