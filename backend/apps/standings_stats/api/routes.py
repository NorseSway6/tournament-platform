from django.http import HttpRequest
from ninja import Router
from ninja.errors import HttpError

from apps.common.api_errors import api_response
from apps.identity_access.api.dependencies import optional_access_token_user
from apps.matches.selectors import get_match_for_statistics
from apps.standings_stats.match_statistics import calculate_match_statistics
from apps.standings_stats.schemas import MatchStatisticsOut, ScorersOut
from apps.standings_stats.selectors import tournament_scorers
from apps.tournaments.selectors import get_public_tournament

match_statistics_router = Router(tags=["Matches"])
tournament_scorers_router = Router(tags=["Tournaments"])


@match_statistics_router.get("/{match_id}/statistics", response=api_response(MatchStatisticsOut))
def get_match_statistics(request: HttpRequest, match_id: int):
    """Возвращает рассчитанную статистику доступного матча."""
    match = get_match_for_statistics(match_id, optional_access_token_user(request))
    if match is None:
        raise HttpError(404, "Match not found")
    return calculate_match_statistics(match)


@tournament_scorers_router.get("/{tournament_id}/scorers", response=api_response(ScorersOut))
def tournament_scorers_list(request: HttpRequest, tournament_id: int):
    """Возвращает бомбардиров публичного турнира."""
    tournament = get_public_tournament(tournament_id)
    if tournament is None:
        raise HttpError(404, "Tournament not found")
    items = tournament_scorers(tournament.id)
    return {"tournament_id": tournament.id, "items": items, "total": len(items)}
