from datetime import date as date_type

from django.http import HttpRequest
from django.utils import timezone as django_timezone
from ninja import Query, Router
from ninja.errors import HttpError

from apps.common.api_errors import api_response
from apps.identity_access.presentation.api.dependencies import access_token_auth, request_user_id
from apps.matches.presentation.api.access import (
    judge_auth,
    require_judge_match,
    require_lease_takeover,
)
from apps.matches.presentation.api.schemas.events import (
    MatchEventsBatchIn,
    MatchEventsBatchOut,
)
from apps.matches.presentation.api.schemas.public import (
    JudgeMatchesOut,
    MatchConfirmIn,
    MatchConfirmOut,
    MatchLeaseActionIn,
    MatchLeaseOut,
    MatchLeaseReleasedOut,
)
from apps.organizations.presentation.api.access import is_platform_admin
from bootstrap.container import matches_operations

judge_router = Router(tags=["Judge"], auth=judge_auth)


@judge_router.get(
    "/me/matches",
    response=api_response(JudgeMatchesOut),
    operation_id="apps_matches_api_routes_judge_my_matches",
)
def my_matches(
    request: HttpRequest,
    date: str = "today",
    timezone: str | None = Query(None, max_length=64),
):
    """Возвращает матчи судьи за дату, без пояса - поясам организаций."""
    try:
        tz = matches_operations.parse_timezone_name(timezone)
    except ValueError as error:
        raise HttpError(422, str(error)) from error
    if date == "today":
        match_date = None if timezone is None else django_timezone.localdate(timezone=tz)
    else:
        try:
            match_date = date_type.fromisoformat(date)
        except ValueError as error:
            raise HttpError(422, "date must be 'today' or an ISO date (YYYY-MM-DD)") from error
    match_ids = (
        None
        if is_platform_admin(request.auth)
        else matches_operations.assigned_match_ids(request_user_id(request))
    )
    matches = matches_operations.matches_for_date(
        match_date,
        match_ids,
        timezone_name=timezone,
    )
    return {
        "date": match_date or django_timezone.localdate(),
        "timezone": timezone,
        "items": matches,
        "total": len(matches),
    }


@judge_router.post(
    "/matches/{match_id}/lease",
    response=api_response(MatchLeaseOut),
    operation_id="apps_matches_api_routes_judge_lease_match",
)
def lease_match(request: HttpRequest, match_id: int):
    """Захватывает матч для назначенного судьи на ограниченное время."""
    require_judge_match(request, match_id)
    return matches_operations.acquire_match_lease(match_id, request_user_id(request))


@judge_router.post(
    "/matches/{match_id}/lease/renew",
    response=api_response(MatchLeaseOut),
    operation_id="apps_matches_api_routes_judge_renew_lease",
)
def renew_lease(request: HttpRequest, match_id: int, payload: MatchLeaseActionIn):
    """Продлевает lease при наличии действующего lease-token."""
    require_judge_match(request, match_id)
    return matches_operations.renew_match_lease(
        match_id, request_user_id(request), payload.lease_token
    )


@judge_router.post(
    "/matches/{match_id}/lease/release",
    response=api_response(MatchLeaseReleasedOut),
    operation_id="apps_matches_api_routes_judge_release_lease",
)
def release_lease(request: HttpRequest, match_id: int, payload: MatchLeaseActionIn):
    """Освобождает lease и оставляет протокол и статус матча без изменений."""
    require_judge_match(request, match_id)
    return matches_operations.release_match_lease(
        match_id, request_user_id(request), payload.lease_token
    )


@judge_router.post(
    "/matches/{match_id}/lease/takeover",
    response=api_response(MatchLeaseOut),
    auth=access_token_auth,
    operation_id="apps_matches_api_routes_judge_takeover_lease",
)
def takeover_lease(request: HttpRequest, match_id: int):
    """Перехватывает live-матч только при отсутствующей или истёкшей аренде."""
    require_lease_takeover(request, match_id)
    return matches_operations.takeover_match_lease(match_id, request_user_id(request))


@judge_router.post(
    "/matches/{match_id}/events/batch",
    response=api_response({201: MatchEventsBatchOut, 200: MatchEventsBatchOut}),
    operation_id="apps_matches_api_routes_judge_post_match_events_batch",
)
def post_match_events_batch(request: HttpRequest, match_id: int, payload: MatchEventsBatchIn):
    """Атомарно отправляет до 100 событий и возвращает итоговый счёт и seq."""
    require_judge_match(request, match_id)
    result, created = matches_operations.append_match_events(
        match_id,
        request_user_id(request),
        [event.model_dump() for event in payload.events],
        payload.lease_token,
    )
    return (201 if created else 200, result)


@judge_router.post(
    "/matches/{match_id}/confirm",
    response=api_response(MatchConfirmOut),
    operation_id="apps_matches_api_routes_judge_confirm_match_result",
)
def confirm_match_result(request: HttpRequest, match_id: int, payload: MatchConfirmIn):
    """Подтверждает завершённый матч после проверки lease-token"""
    require_judge_match(request, match_id)
    return matches_operations.confirm_match(match_id, request_user_id(request), payload.lease_token)
