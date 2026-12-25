from django.http import HttpRequest
from ninja import File, Query, Router, UploadedFile
from ninja.errors import HttpError

from apps.common.api_errors import api_response
from apps.common.cache import cache_public_result
from apps.common.schemas import PhotoUrlOut
from apps.identity_access.api.dependencies import access_token_auth, request_user_id
from apps.teams.access import captain_auth
from apps.teams.api.entries import router as entries_router
from apps.teams.schemas.captain import (
    CaptainTeamCreateIn,
    CaptainTeamOut,
    CaptainTeamPatchIn,
    CaptainTeamsOut,
    CaptainTransferIn,
    EntryPlayersOut,
    EntryPlayersReadOut,
    EntryPlayersUpdateIn,
    TeamCaptainOut,
)
from apps.teams.schemas.common import PlayerOut, PublicSearchOut, TeamOut
from apps.teams.schemas.organizer import (
    EntryDecisionIn,
    EntryDecisionOut,
)
from apps.teams.selectors import public_player, public_search, public_team
from apps.teams.services.captain import (
    create_captain_team,
    list_captain_teams,
    transfer_captain_team,
    update_captain_team,
)
from apps.teams.services.entries import (
    get_captain_entry_players,
    update_captain_entry_players,
)
from apps.teams.services.organizer import decide_organizer_entry
from apps.teams.services.photos import update_captain_player_photo
from apps.tournaments.access import tournament_organizer_auth as organizer_auth

router = Router(tags=["Teams and players"])
router.add_router("", entries_router)
captain_router = Router(tags=["Captain"], auth=captain_auth)
organizer_router = Router(tags=["Organizer — entries"], auth=organizer_auth)


@router.get("/search", response=api_response(PublicSearchOut), tags=["Public search"])
@cache_public_result(300)
def search_public_teams_and_players(
    request: HttpRequest,
    q: str = Query(..., min_length=1, max_length=100),
):
    """Ищет команды и игроков в принятых заявках публичных турниров."""
    return public_search(q, limit=10)


@router.get("/teams/{team_id}", response=api_response(TeamOut))
@cache_public_result(300)
def get_team(request: HttpRequest, team_id: int):
    """Отдаёт публичную карточку команды"""
    team = public_team(team_id)
    if team is None:
        raise HttpError(404, "Team not found")
    return team


@router.get("/players/{player_id}", response=api_response(PlayerOut))
@cache_public_result(300)
def get_player(request: HttpRequest, player_id: int):
    """Отдаёт публичную карточку игрока"""
    player = public_player(player_id)
    if player is None:
        raise HttpError(404, "Player not found")
    return player


@captain_router.put(
    "/entries/{entry_id}/players/{entry_player_id}/photo",
    response=api_response(PhotoUrlOut),
)
def put_entry_player_photo(
    request: HttpRequest,
    entry_id: int,
    entry_player_id: int,
    file: UploadedFile = File(...),
):
    """Загружает фото игрока без связанного аккаунта в заявке капитана."""
    try:
        photo_url = update_captain_player_photo(
            request_user_id(request), entry_id, entry_player_id, file
        )
    except ValueError as error:
        raise HttpError(400, str(error)) from error
    except PermissionError as error:
        raise HttpError(403, str(error)) from error
    return {"photo_url": photo_url}


@captain_router.delete(
    "/entries/{entry_id}/players/{entry_player_id}/photo",
    response=api_response({204: None}),
)
def delete_entry_player_photo(request: HttpRequest, entry_id: int, entry_player_id: int):
    """Удаляет фото игрока без связанного аккаунта в заявке капитана."""
    try:
        update_captain_player_photo(request_user_id(request), entry_id, entry_player_id, None)
    except PermissionError as error:
        raise HttpError(403, str(error)) from error
    return 204, None


@router.patch(
    "/teams/{team_id}", response=api_response(CaptainTeamOut), auth=captain_auth, tags=["Captain"]
)
def patch_team(request: HttpRequest, team_id: int, payload: CaptainTeamPatchIn):
    """Обновляет название или город команды текущего капитана."""
    return update_captain_team(
        request_user_id(request), team_id, payload.model_dump(exclude_unset=True)
    )


@captain_router.post("/teams", response=api_response({201: CaptainTeamOut}), auth=access_token_auth)
def create_team(request: HttpRequest, payload: CaptainTeamCreateIn):
    """Создаёт команду, привязанную к текущему пользователю как к капитану."""
    captain_id = request_user_id(request)
    team = create_captain_team(captain_id, payload.model_dump())
    return 201, team


@captain_router.post("/teams/{team_id}/captain", response=api_response(TeamCaptainOut))
def transfer_team_captain(request: HttpRequest, team_id: int, payload: CaptainTransferIn):
    """Передаёт капитанство команды другому пользователю."""
    return transfer_captain_team(request_user_id(request), team_id, payload.identifier)


@captain_router.get("/me/teams", response=api_response(CaptainTeamsOut))
def my_teams(request: HttpRequest):
    """Возвращает команды текущего капитана и их заявки на турниры."""
    teams = list_captain_teams(request_user_id(request))
    return {"items": teams, "total": len(teams)}


@captain_router.get("/entries/{entry_id}/players", response=api_response(EntryPlayersReadOut))
def get_entry_players(request: HttpRequest, entry_id: int):
    """Возвращает ростер заявки капитана, включая удалённых игроков."""
    return get_captain_entry_players(request_user_id(request), entry_id)


@captain_router.put("/entries/{entry_id}/players", response=api_response(EntryPlayersOut))
def put_entry_players(request: HttpRequest, entry_id: int, payload: EntryPlayersUpdateIn):
    """Заменяет список игроков заявки капитана и их игровые номера."""
    return update_captain_entry_players(
        request_user_id(request),
        entry_id,
        [player.model_dump() for player in payload.players],
    )


@organizer_router.patch("/entries/{entry_id}", response=api_response(EntryDecisionOut))
def organizer_entry_decision(request: HttpRequest, entry_id: int, payload: EntryDecisionIn):
    """Принимает или отклоняет ожидающую заявку турнира."""
    from apps.teams.models import TournamentEntry
    from apps.tournaments.access import require_organizer_tournament

    tournament_id = (
        TournamentEntry.objects.filter(pk=entry_id).values_list("tournament_id", flat=True).first()
    )
    if tournament_id is None:
        raise HttpError(404, "Entry not found")
    require_organizer_tournament(request, tournament_id)
    return decide_organizer_entry(entry_id, payload.status, payload.decision_comment)
