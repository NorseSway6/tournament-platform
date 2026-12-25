from django.http import HttpRequest
from ninja import Router
from ninja.errors import HttpError

from apps.common.api_errors import api_response
from apps.matches.presentation.api.access import organizer_auth, require_organizer_match
from apps.registrations.presentation.api.schemas import (
    MatchLineupDecisionIn,
    MatchLineupDecisionOut,
)
from bootstrap.container import registrations_operations

organizer_router = Router(tags=["Organizer — matches"], auth=organizer_auth)


@organizer_router.patch(
    "/lineups/{lineup_id}",
    response=api_response(MatchLineupDecisionOut),
    operation_id="apps_matches_api_routes_organizer_organizer_match_lineup_decision",
)
def organizer_match_lineup_decision(
    request: HttpRequest, lineup_id: int, payload: MatchLineupDecisionIn
):
    """Принимает или отклоняет отправленный капитаном состав на матч."""

    match_id = registrations_operations.lineup_match_id(lineup_id)
    if match_id is None:
        raise HttpError(404, "Lineup not found")
    require_organizer_match(request, match_id)
    return registrations_operations.decide_organizer_match_lineup(
        lineup_id, payload.status, payload.reject_reason
    )
