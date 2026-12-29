from django.http import HttpRequest
from ninja import Router

from apps.common.api_errors import api_response
from apps.matches.presentation.api.access import (
    judge_auth,
    require_judge_match,
)
from apps.registrations.presentation.api.schemas import JudgeLineupsOut
from bootstrap.container import registrations_operations

judge_router = Router(tags=["Judge"], auth=judge_auth)


@judge_router.get(
    "/matches/{match_id}/lineups",
    response=api_response(JudgeLineupsOut),
    operation_id="apps_matches_api_routes_judge_judge_match_lineups",
)
def judge_match_lineups(request: HttpRequest, match_id: int):
    """Возвращает заявки обоих участников матча и составы игроков."""
    require_judge_match(request, match_id)
    return registrations_operations.get_match_lineups_for_judge(match_id)
