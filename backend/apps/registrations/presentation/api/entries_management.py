from django.http import HttpRequest
from ninja import File, Router, Status, UploadedFile
from ninja.errors import HttpError

from apps.common.api_errors import api_response
from apps.common.schemas import PhotoUrlOut
from apps.identity_access.presentation.api.dependencies import request_user_id
from apps.registrations.presentation.api.entry_decision_schemas import (
    EntryDecisionIn,
    EntryDecisionOut,
)
from apps.registrations.presentation.api.entry_schemas import (
    EntryPlayersOut,
    EntryPlayersReadOut,
    EntryPlayersUpdateIn,
)
from apps.teams.presentation.api.access import captain_auth
from apps.tournaments.presentation.api.access import tournament_organizer_auth as organizer_auth
from bootstrap.container import registrations_operations

router = Router(tags=["Teams and players"])
captain_router = Router(tags=["Captain"], auth=captain_auth)
organizer_router = Router(tags=["Organizer — entries"], auth=organizer_auth)


@captain_router.put(
    "/entries/{entry_id}/players/{entry_player_id}/photo",
    response=api_response(PhotoUrlOut),
    operation_id="apps_teams_api_routes_put_entry_player_photo",
)
def put_entry_player_photo(
    request: HttpRequest,
    entry_id: int,
    entry_player_id: int,
    file: UploadedFile = File(...),
):
    """Загружает фото игрока без связанного аккаунта в заявке капитана."""
    try:
        photo_url = registrations_operations.update_captain_player_photo(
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
    operation_id="apps_teams_api_routes_delete_entry_player_photo",
)
def delete_entry_player_photo(request: HttpRequest, entry_id: int, entry_player_id: int):
    """Удаляет фото игрока без связанного аккаунта в заявке капитана."""
    try:
        registrations_operations.update_captain_player_photo(
            request_user_id(request), entry_id, entry_player_id, None
        )
    except PermissionError as error:
        raise HttpError(403, str(error)) from error
    return Status(204, None)


@captain_router.get(
    "/entries/{entry_id}/players",
    response=api_response(EntryPlayersReadOut),
    operation_id="apps_teams_api_routes_get_entry_players",
)
def get_entry_players(request: HttpRequest, entry_id: int):
    """Возвращает ростер заявки капитана, включая удалённых игроков."""
    return registrations_operations.get_captain_entry_players(request_user_id(request), entry_id)


@captain_router.put(
    "/entries/{entry_id}/players",
    response=api_response(EntryPlayersOut),
    operation_id="apps_teams_api_routes_put_entry_players",
)
def put_entry_players(request: HttpRequest, entry_id: int, payload: EntryPlayersUpdateIn):
    """Заменяет список игроков заявки капитана и их игровые номера."""
    return registrations_operations.update_captain_entry_players(
        request_user_id(request),
        entry_id,
        [player.model_dump() for player in payload.players],
    )


@organizer_router.patch(
    "/entries/{entry_id}",
    response=api_response(EntryDecisionOut),
    operation_id="apps_teams_api_routes_organizer_entry_decision",
)
def organizer_entry_decision(request: HttpRequest, entry_id: int, payload: EntryDecisionIn):
    """Принимает или отклоняет ожидающую заявку турнира."""
    from apps.tournaments.presentation.api.access import require_organizer_tournament

    tournament_id = registrations_operations.entry_tournament_id(entry_id)
    if tournament_id is None:
        raise HttpError(404, "Entry not found")
    require_organizer_tournament(request, tournament_id)
    return registrations_operations.decide_organizer_entry(
        entry_id, payload.status, payload.decision_comment
    )
