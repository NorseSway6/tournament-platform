from django.http import HttpRequest
from ninja import Router

from apps.common.api_errors import api_response
from apps.matches.presentation.api.access import organizer_auth, require_organizer_match
from apps.matches.presentation.api.schemas.organizer import OrganizerMatchOut
from apps.organizations.presentation.api.access import require_organizer_organization
from apps.schedule.presentation.api.schemas import (
    AvailableJudgesOut,
    MatchOfficialsIn,
    MatchOfficialsOut,
    MatchSchedulePatchIn,
    OrganizerMatchCreateIn,
    VenueListOut,
    VenueOut,
    VenuePatchIn,
    VenueWriteIn,
)
from apps.tournaments.presentation.api.access import require_organizer_tournament
from bootstrap.container import matches_operations, schedule_operations

organizer_router = Router(tags=["Organizer — matches"], auth=organizer_auth)


@organizer_router.post(
    "/tournaments/{tournament_id}/matches",
    response=api_response({201: OrganizerMatchOut}),
    operation_id="apps_matches_api_routes_organizer_organizer_match_create",
)
def organizer_match_create(
    request: HttpRequest, tournament_id: int, payload: OrganizerMatchCreateIn
):
    """Создаёт матч в этапе турнира организации-организатора."""
    require_organizer_tournament(request, tournament_id)
    match = schedule_operations.create_organizer_match(tournament_id, payload.model_dump())
    return 201, match


@organizer_router.patch(
    "/matches/{match_id}/schedule",
    response=api_response(OrganizerMatchOut),
    operation_id="apps_matches_api_routes_organizer_organizer_match_reschedule",
)
def organizer_match_reschedule(request: HttpRequest, match_id: int, payload: MatchSchedulePatchIn):
    """Переносит запланированный или отложенный матч."""
    require_organizer_match(request, match_id)
    return schedule_operations.reschedule_organizer_match(
        match_id, payload.model_dump(exclude_unset=True)
    )


@organizer_router.post(
    "/matches/{match_id}/postpone",
    response=api_response(OrganizerMatchOut),
    operation_id="apps_matches_api_routes_organizer_organizer_match_postpone",
)
def organizer_match_postpone(request: HttpRequest, match_id: int):
    """Переводит запланированный матч в статус отложенного."""
    require_organizer_match(request, match_id)
    return matches_operations.postpone_organizer_match(match_id)


@organizer_router.put(
    "/matches/{match_id}/officials",
    response=api_response(MatchOfficialsOut),
    operation_id="apps_matches_api_routes_organizer_organizer_match_officials",
)
def organizer_match_officials(request: HttpRequest, match_id: int, payload: MatchOfficialsIn):
    """Полностью назначает официальных лиц матча."""
    require_organizer_match(request, match_id)
    return schedule_operations.replace_match_officials(
        match_id, [item.model_dump() for item in payload.officials]
    )


@organizer_router.get(
    "/organizations/{organization_id}/venues",
    response=api_response(VenueListOut),
    operation_id="apps_matches_api_routes_organizer_organizer_venues_list",
)
def organizer_venues_list(request: HttpRequest, organization_id: int):
    """Выводит список площадок, относящихся к организации, выбранной в URL-адресе."""
    require_organizer_organization(request, organization_id)
    items = schedule_operations.list_organizer_venues(organization_id)
    return {"items": items, "total": len(items)}


@organizer_router.post(
    "/organizations/{organization_id}/venues",
    response=api_response({201: VenueOut}),
    operation_id="apps_matches_api_routes_organizer_organizer_venue_create",
)
def organizer_venue_create(request: HttpRequest, organization_id: int, payload: VenueWriteIn):
    """Создает площадку в рамках выбранной организации."""
    require_organizer_organization(request, organization_id)
    venue = schedule_operations.create_organizer_venue(organization_id, payload.model_dump())
    return 201, venue


@organizer_router.get(
    "/organizations/{organization_id}/venues/{venue_id}",
    response=api_response(VenueOut),
    operation_id="apps_matches_api_routes_organizer_organizer_venue_detail",
)
def organizer_venue_detail(request: HttpRequest, organization_id: int, venue_id: int):
    """Возвращает один объект в рамках выбранной организации."""
    require_organizer_organization(request, organization_id)
    return schedule_operations.get_organizer_venue(organization_id, venue_id)


@organizer_router.patch(
    "/organizations/{organization_id}/venues/{venue_id}",
    response=api_response(VenueOut),
    operation_id="apps_matches_api_routes_organizer_organizer_venue_patch",
)
def organizer_venue_patch(
    request: HttpRequest, organization_id: int, venue_id: int, payload: VenuePatchIn
):
    """Частично обновляет данные площадки."""
    require_organizer_organization(request, organization_id)
    return schedule_operations.update_organizer_venue(
        organization_id, venue_id, payload.model_dump(exclude_unset=True)
    )


@organizer_router.delete(
    "/organizations/{organization_id}/venues/{venue_id}",
    response=api_response({204: None}),
    operation_id="apps_matches_api_routes_organizer_organizer_venue_delete",
)
def organizer_venue_delete(request: HttpRequest, organization_id: int, venue_id: int):
    """Удаляет площадку, связанные матчи остаются без площадки."""
    require_organizer_organization(request, organization_id)
    schedule_operations.delete_organizer_venue(organization_id, venue_id)
    return 204, None


@organizer_router.get(
    "/organizations/{organization_id}/judges",
    response=api_response(AvailableJudgesOut),
    operation_id="apps_matches_api_routes_organizer_organizer_available_judges",
)
def organizer_available_judges(request: HttpRequest, organization_id: int):
    """Возвращает активных судей из пула выбранной организации."""
    require_organizer_organization(request, organization_id)
    items = schedule_operations.list_available_judges(organization_id)
    return {"items": items, "total": len(items)}
