from django.http import HttpRequest
from ninja import Router

from apps.common.api_errors import api_response
from apps.identity_access.presentation.api.dependencies import request_user_id
from apps.registrations.presentation.api.schemas import (
    LineupCheckOut,
    LineupUpdateIn,
    MatchLineupOut,
)
from apps.teams.presentation.api.access import captain_auth
from bootstrap.container import registrations_operations

captain_router = Router(tags=["Captain"], auth=captain_auth)


@captain_router.get(
    "/matches/{match_id}/lineup",
    response=api_response(MatchLineupOut),
    operation_id="apps_matches_api_routes_captain_get_captain_lineup",
)
def get_captain_lineup(request: HttpRequest, match_id: int):
    """Возвращает текущий состав или предзаполненный ростер капитана."""
    return registrations_operations.get_captain_match_lineup(request_user_id(request), match_id)


@captain_router.put(
    "/matches/{match_id}/lineup",
    response=api_response(MatchLineupOut),
    operation_id="apps_matches_api_routes_captain_put_captain_lineup",
)
def put_captain_lineup(request: HttpRequest, match_id: int, payload: LineupUpdateIn):
    """Сохраняет состав капитана и комментарий как черновик."""
    data = payload.model_dump()
    return registrations_operations.update_captain_match_lineup(
        request_user_id(request), match_id, data["players"], data["comment"]
    )


@captain_router.post(
    "/matches/{match_id}/lineup/submit",
    response=api_response(LineupCheckOut),
    operation_id="apps_matches_api_routes_captain_submit_match_lineup",
)
def submit_match_lineup(request: HttpRequest, match_id: int):
    """Проверяет и отправляет состав матча на рассмотрение."""
    return registrations_operations.submit_captain_match_lineup(request_user_id(request), match_id)


@captain_router.get(
    "/lineups/{lineup_id}/check",
    response=api_response(LineupCheckOut),
    operation_id="apps_matches_api_routes_captain_check_match_lineup",
)
def check_match_lineup(request: HttpRequest, lineup_id: int):
    """Возвращает ошибки и счётчики проверки состава капитана."""
    return registrations_operations.check_captain_lineup(request_user_id(request), lineup_id)
