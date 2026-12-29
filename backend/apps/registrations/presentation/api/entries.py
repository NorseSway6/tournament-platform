from django.http import HttpRequest
from ninja import Router, Status
from ninja.errors import HttpError

from apps.common.api_errors import api_response
from apps.common.cache import cache_public_result
from apps.identity_access.presentation.api.dependencies import request_user_id
from apps.registrations.presentation.api.entry_schemas import CaptainEntryOut, EntryCreateIn
from apps.teams.presentation.api.access import captain_auth
from apps.tournaments.presentation.api.schemas.public import PublicParticipantsOut
from bootstrap.container import registrations_operations, tournaments_operations

router = Router(tags=["Teams and players", "Tournament entries"])


@router.get(
    "/tournaments/{tournament_id}/entries",
    response=api_response(PublicParticipantsOut),
    operation_id="apps_teams_api_entries_tournament_participants",
)
@cache_public_result(300)
def tournament_participants(request: HttpRequest, tournament_id: int):
    """Возвращает принятые команды турнира, доступного для публичного просмотра."""
    tournament = tournaments_operations.get_public_tournament(tournament_id)
    if tournament is None:
        raise HttpError(404, "Tournament not found")
    return registrations_operations.accepted_participants(tournament.id)


@router.post(
    "/tournaments/{tournament_id}/entries",
    response=api_response({201: CaptainEntryOut}),
    tags=["Captain"],
    auth=captain_auth,
    operation_id="apps_teams_api_entries_create_tournament_entry",
)
def create_tournament_entry(request: HttpRequest, tournament_id: int, payload: EntryCreateIn):
    """Подаёт заявку принадлежащей текущему капитану команды."""
    entry = registrations_operations.create_captain_tournament_entry(
        request_user_id(request), tournament_id, payload.team_id
    )
    return Status(201, entry)
