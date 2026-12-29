from django.http import HttpRequest
from ninja import Router, Status
from ninja.errors import HttpError

from apps.common.api_errors import api_response
from apps.common.cache import cache_public_result
from apps.identity_access.presentation.api.dependencies import access_token_auth, request_user_id
from apps.teams.presentation.api.access import captain_auth
from apps.teams.presentation.api.schemas.captain import (
    CaptainTeamCreateIn,
    CaptainTeamOut,
    CaptainTeamPatchIn,
    CaptainTeamsOut,
    CaptainTransferIn,
    TeamCaptainOut,
)
from apps.teams.presentation.api.schemas.common import PlayerOut, TeamOut
from bootstrap.container import teams_operations

router = Router(tags=["Teams and players"])
captain_router = Router(tags=["Captain"], auth=captain_auth)


@router.get(
    "/teams/{team_id}",
    response=api_response(TeamOut),
    operation_id="apps_teams_api_routes_get_team",
)
@cache_public_result(300)
def get_team(request: HttpRequest, team_id: int):
    """Отдаёт публичную карточку команды"""
    team = teams_operations.public_team(team_id)
    if team is None:
        raise HttpError(404, "Team not found")
    return team


@router.get(
    "/players/{player_id}",
    response=api_response(PlayerOut),
    operation_id="apps_teams_api_routes_get_player",
)
@cache_public_result(300)
def get_player(request: HttpRequest, player_id: int):
    """Отдаёт публичную карточку игрока"""
    player = teams_operations.public_player(player_id)
    if player is None:
        raise HttpError(404, "Player not found")
    return player


@router.patch(
    "/teams/{team_id}",
    response=api_response(CaptainTeamOut),
    auth=captain_auth,
    tags=["Captain"],
    operation_id="apps_teams_api_routes_patch_team",
)
def patch_team(request: HttpRequest, team_id: int, payload: CaptainTeamPatchIn):
    """Обновляет название или город команды текущего капитана."""
    return teams_operations.update_captain_team(
        request_user_id(request), team_id, payload.model_dump(exclude_unset=True)
    )


@captain_router.post(
    "/teams",
    response=api_response({201: CaptainTeamOut}),
    auth=access_token_auth,
    operation_id="apps_teams_api_routes_create_team",
)
def create_team(request: HttpRequest, payload: CaptainTeamCreateIn):
    """Создаёт команду, привязанную к текущему пользователю как к капитану."""
    captain_id = request_user_id(request)
    team = teams_operations.create_captain_team(captain_id, payload.model_dump())
    return Status(201, team)


@captain_router.post(
    "/teams/{team_id}/captain",
    response=api_response(TeamCaptainOut),
    operation_id="apps_teams_api_routes_transfer_team_captain",
)
def transfer_team_captain(request: HttpRequest, team_id: int, payload: CaptainTransferIn):
    """Передаёт капитанство команды другому пользователю."""
    return teams_operations.transfer_captain_team(
        request_user_id(request), team_id, payload.identifier
    )


@captain_router.get(
    "/me/teams",
    response=api_response(CaptainTeamsOut),
    operation_id="apps_teams_api_routes_my_teams",
)
def my_teams(request: HttpRequest):
    """Возвращает команды текущего капитана и их заявки на турниры."""
    teams = teams_operations.list_captain_teams(request_user_id(request))
    return {"items": teams, "total": len(teams)}
