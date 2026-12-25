from django.http import HttpRequest
from django.utils import timezone as django_timezone
from ninja import Query, Router
from ninja.errors import HttpError

from apps.common.api_errors import api_response
from apps.identity_access.presentation.api.dependencies import request_user_id
from apps.matches.presentation.api.schemas.public import TodayOut
from apps.teams.presentation.api.access import captain_auth
from bootstrap.container import matches_operations

captain_router = Router(tags=["Captain"], auth=captain_auth)


@captain_router.get(
    "/me/today",
    response=api_response(TodayOut),
    operation_id="apps_matches_api_routes_captain_captain_today_matches",
)
def captain_today_matches(request: HttpRequest, timezone: str | None = Query(None, max_length=64)):
    """Возвращает сегодняшние матчи команд капитана, без пояса — по поясам организаций."""
    try:
        tz = matches_operations.parse_timezone_name(timezone)
    except ValueError as error:
        raise HttpError(422, str(error)) from error
    match_date = None if timezone is None else django_timezone.localdate(timezone=tz)
    matches = matches_operations.matches_for_captain_date(
        match_date,
        request_user_id(request),
        timezone_name=timezone,
    )
    return {
        "date": match_date or django_timezone.localdate(),
        "timezone": timezone,
        "items": matches,
        "total": len(matches),
    }
