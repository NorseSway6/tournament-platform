from django.http import HttpRequest
from ninja import Query, Router

from apps.common.api_errors import api_response
from apps.common.cache import cache_public_result
from apps.search.presentation.api.schemas import PublicSearchOut
from bootstrap.container import search_use_case

router = Router(tags=["Teams and players"])


@router.get(
    "/search",
    response=api_response(PublicSearchOut),
    tags=["Public search"],
    operation_id="apps_teams_api_routes_search_public_teams_and_players",
)
@cache_public_result(300)
def search_public_teams_and_players(
    request: HttpRequest,
    q: str = Query(..., min_length=1, max_length=100),
):
    """Ищет команды и игроков в принятых заявках публичных турниров."""
    return search_use_case.search(q, limit=10)
