from datetime import date as date_type

from django.http import HttpRequest
from ninja import Query, Router, Status
from ninja.errors import HttpError

from apps.common.api_errors import api_response
from apps.identity_access.presentation.api.dependencies import actor_context
from apps.matches.presentation.api.access import (
    organizer_auth,
    require_organizer_match,
)
from apps.matches.presentation.api.schemas.events import ProtocolCorrectionIn, ProtocolCorrectionOut
from apps.matches.presentation.api.schemas.organizer import (
    MatchCloseLiveIn,
    MatchTechnicalResultIn,
    OrganizerMatchOut,
)
from apps.matches.presentation.api.schemas.public import MatchDetailOut, MatchPage
from apps.matches.presentation.api.schemas.types import MatchStatus
from apps.schedule.presentation.api.schemas import OrganizerMatchCreateIn
from apps.tournaments.presentation.api.access import require_organizer_tournament
from bootstrap.container import match_commands, matches_operations, schedule_operations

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
    return Status(201, match)


@organizer_router.get(
    "/tournaments/{tournament_id}/matches",
    response=api_response(MatchPage),
    operation_id="apps_matches_api_routes_organizer_organizer_match_list",
)
def organizer_match_list(
    request: HttpRequest,
    tournament_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: MatchStatus | None = None,
    team: int | None = Query(None, ge=1),
    date_from: date_type | None = None,
    date_to: date_type | None = None,
    stage_id: int | None = Query(None, ge=1),
    round_id: int | None = Query(None, ge=1),
    group_id: int | None = Query(None, ge=1),
):
    """Возвращает все матчи турнира организатора, включая черновики."""
    require_organizer_tournament(request, tournament_id)
    if date_from and date_to and date_from > date_to:
        raise HttpError(422, "date_from must be earlier than or equal to date_to")
    return matches_operations.organizer_matches(
        tournament_id,
        page=page,
        page_size=page_size,
        status=status,
        team_id=team,
        stage_id=stage_id,
        round_id=round_id,
        group_id=group_id,
        date_from=date_from,
        date_to=date_to,
    )


@organizer_router.get(
    "/matches/{match_id}",
    response=api_response(MatchDetailOut),
    operation_id="apps_matches_api_routes_organizer_organizer_match_detail",
)
def organizer_match_detail(request: HttpRequest, match_id: int):
    """Возвращает протокол матча организатору независимо от видимости турнира."""
    require_organizer_match(request, match_id)
    match = matches_operations.get_organizer_match(match_id)
    if match is None:
        raise HttpError(404, "Match not found")
    return match


@organizer_router.post(
    "/matches/{match_id}/open-lineups",
    response=api_response(OrganizerMatchOut),
    operation_id="apps_matches_api_routes_organizer_organizer_match_open_lineups",
)
def organizer_match_open_lineups(request: HttpRequest, match_id: int):
    """Открывает подачу заявок на матч, переводя его в lineups_open."""
    return match_commands.open_lineups(actor_context(request), match_id)


@organizer_router.post(
    "/matches/{match_id}/cancel",
    response=api_response(OrganizerMatchOut),
    operation_id="apps_matches_api_routes_organizer_organizer_match_cancel",
)
def organizer_match_cancel(request: HttpRequest, match_id: int):
    """Отменяет матч, который ещё не был завершён."""
    return match_commands.cancel(actor_context(request), match_id)


@organizer_router.post(
    "/matches/{match_id}/technical-result",
    response=api_response(OrganizerMatchOut),
    operation_id="apps_matches_api_routes_organizer_organizer_match_technical_result",
)
def organizer_match_technical_result(
    request: HttpRequest, match_id: int, payload: MatchTechnicalResultIn
):
    """Присваивает матчу технический результат с итоговым счётом."""
    return match_commands.technical(
        actor_context(request),
        match_id,
        payload.home_score,
        payload.away_score,
        payload.result_type,
    )


@organizer_router.post(
    "/matches/{match_id}/close-live",
    response=api_response(OrganizerMatchOut),
    operation_id="apps_matches_api_routes_organizer_organizer_match_close_live",
)
def organizer_match_close_live(request: HttpRequest, match_id: int, payload: MatchCloseLiveIn):
    """Принудительно завершает зависший live-матч с указанным счётом."""
    return match_commands.close(
        actor_context(request), match_id, payload.home_score, payload.away_score
    )


@organizer_router.post(
    "/matches/{match_id}/corrections",
    response=api_response(ProtocolCorrectionOut),
    operation_id="apps_matches_api_routes_organizer_organizer_protocol_correction",
)
def organizer_protocol_correction(
    request: HttpRequest,
    match_id: int,
    payload: ProtocolCorrectionIn,
):
    """Регистрирует исправление протокола с обязательным указанием причины для целей аудита."""
    return match_commands.correct(
        actor_context(request),
        match_id,
        payload.target_event_id,
        payload.action,
        payload.replacement.model_dump() if payload.replacement else None,
        payload.reason,
    )
