from django.http import HttpRequest
from ninja import Router
from ninja.errors import HttpError

from apps.common.api_errors import api_response
from apps.identity_access.presentation.api.dependencies import optional_access_token_user
from apps.standings_stats.presentation.api.schemas import MatchStatisticsOut, ScorersOut
from bootstrap.container import (
    match_statistics_use_case,
    matches_operations,
    standings_stats_operations,
    tournaments_operations,
)

match_statistics_router = Router(tags=["Matches"])
tournament_scorers_router = Router(tags=["Tournaments"])


@match_statistics_router.get(
    "/{match_id}/statistics",
    response=api_response(MatchStatisticsOut),
    operation_id="apps_standings_stats_api_routes_get_match_statistics",
)
def get_match_statistics(request: HttpRequest, match_id: int):
    """Возвращает рассчитанную статистику доступного матча."""
    match = matches_operations.get_match_for_statistics(
        match_id, optional_access_token_user(request)
    )
    if match is None:
        raise HttpError(404, "Match not found")
    return match_statistics_use_case.calculate(match.id)


@tournament_scorers_router.get(
    "/{tournament_id}/scorers",
    response=api_response(ScorersOut),
    operation_id="apps_standings_stats_api_routes_tournament_scorers_list",
)
def tournament_scorers_list(request: HttpRequest, tournament_id: int):
    """Возвращает бомбардиров публичного турнира."""
    tournament = tournaments_operations.get_public_tournament(tournament_id)
    if tournament is None:
        raise HttpError(404, "Tournament not found")
    items = standings_stats_operations.tournament_scorers(tournament.id)
    return {"tournament_id": tournament.id, "items": items, "total": len(items)}
