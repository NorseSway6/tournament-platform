from typing import Literal

from django.http import HttpRequest
from ninja import Query, Router
from ninja.errors import HttpError

from apps.common.api_errors import api_response
from apps.common.cache import cache_public_result
from apps.common.pagination import paginate
from apps.tournaments.presentation.api.schemas.public import TournamentListResponse, TournamentOut
from apps.tournaments.presentation.api.schemas.standings import StandingsOut
from apps.tournaments.presentation.api.schemas.types import StageKind
from bootstrap.container import standings_stats_operations, tournaments_operations

public_router = Router(tags=["Tournaments"])
PublicTournamentStatus = Literal["registration", "ongoing", "finished"]


@public_router.get(
    "",
    response=api_response(TournamentListResponse),
    operation_id="apps_tournaments_api_routes_public_list_tournaments",
)
@cache_public_result(300)
def list_tournaments(
    request: HttpRequest,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: PublicTournamentStatus | None = None,
    league: StageKind | None = None,
    search: str | None = Query(None, max_length=200),
):
    """Возвращает страницу публичных турниров с фильтрами и поиском по названию"""
    queryset = tournaments_operations.public_tournaments(
        status=status, stage_kind=league, search=search
    )
    return paginate(queryset, page, page_size)


@public_router.get(
    "/{tournament_id}",
    response=api_response(TournamentOut),
    operation_id="apps_tournaments_api_routes_public_get_tournament",
)
@cache_public_result(300)
def get_tournament(request: HttpRequest, tournament_id: int):
    """Возвращает публичную карточку турнира"""
    tournament = tournaments_operations.get_public_tournament(tournament_id)
    if tournament is None:
        raise HttpError(404, "Tournament not found")
    return tournament


@public_router.get(
    "/{tournament_id}/standings",
    response=api_response(StandingsOut),
    operation_id="apps_tournaments_api_routes_public_tournament_standings",
)
def tournament_standings(request: HttpRequest, tournament_id: int):
    """Возвращает таблицы этапов публичного турнира."""
    tournament = tournaments_operations.get_public_tournament(tournament_id)
    if tournament is None:
        raise HttpError(404, "Tournament not found")
    return standings_stats_operations.calculate_tournament_standings(tournament)
