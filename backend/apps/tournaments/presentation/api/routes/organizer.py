from django.http import HttpRequest
from ninja import Query, Router, Status

from apps.common.api_errors import api_response
from apps.tournaments.presentation.api.access import (
    require_organizer_group,
    require_organizer_organization_access,
    require_organizer_round,
    require_organizer_stage,
    require_organizer_tournament,
)
from apps.tournaments.presentation.api.access import tournament_organizer_auth as organizer_auth
from apps.tournaments.presentation.api.schemas.organizer import (
    GroupEntriesReplaceIn,
    GroupPatchIn,
    GroupWriteIn,
    OrganizerEntriesOut,
    OrganizerGroupEntriesOut,
    OrganizerGroupOut,
    OrganizerGroupsOut,
    OrganizerRoundOut,
    OrganizerRoundsOut,
    OrganizerStageOut,
    OrganizerStagesOut,
    OrganizerTournamentListOut,
    OrganizerTournamentOut,
    OrganizerTournamentPatchIn,
    OrganizerTournamentWriteIn,
    RegulationIn,
    RoundPatchIn,
    RoundWriteIn,
    StagePatchIn,
    StageWriteIn,
)
from bootstrap.container import tournaments_operations

require_organizer_organization = require_organizer_organization_access

organizer_router = Router(tags=["Organizer — tournaments"], auth=organizer_auth)


@organizer_router.get(
    "/tournaments",
    response=api_response(OrganizerTournamentListOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_tournament_list",
)
def organizer_tournament_list(request: HttpRequest, organization_id: int = Query(..., ge=1)):
    """Возвращает турниры для указанной организации"""
    require_organizer_organization_access(request, organization_id)
    items = tournaments_operations.list_organizer_tournaments(organization_id, request.auth.pk)
    return {"items": items, "total": len(items)}


@organizer_router.post(
    "/tournaments",
    response=api_response({201: OrganizerTournamentOut}),
    operation_id="apps_tournaments_api_routes_organizer_organizer_tournament_create",
)
def organizer_tournament_create(request: HttpRequest, payload: OrganizerTournamentWriteIn):
    """Создает турнир в рамках указанной организации"""
    require_organizer_organization(request, payload.organization_id)
    tournament = tournaments_operations.create_organizer_tournament(payload.model_dump())
    return Status(201, tournament)


@organizer_router.get(
    "/tournaments/{tournament_id}",
    response=api_response(OrganizerTournamentOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_tournament_detail",
)
def organizer_tournament_detail(request: HttpRequest, tournament_id: int):
    """Возвращает один турнир"""
    require_organizer_tournament(request, tournament_id)
    return tournaments_operations.get_organizer_tournament(tournament_id)


@organizer_router.patch(
    "/tournaments/{tournament_id}",
    response=api_response(OrganizerTournamentOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_tournament_patch",
)
def organizer_tournament_patch(
    request: HttpRequest, tournament_id: int, payload: OrganizerTournamentPatchIn
):
    """Частично обновляет редактируемые поля турнира."""
    require_organizer_tournament(request, tournament_id)
    return tournaments_operations.update_organizer_tournament(
        tournament_id, payload.model_dump(exclude_unset=True)
    )


@organizer_router.delete(
    "/tournaments/{tournament_id}",
    response=api_response({204: None}),
    operation_id="apps_tournaments_api_routes_organizer_organizer_tournament_delete",
)
def organizer_tournament_delete(request: HttpRequest, tournament_id: int):
    """Удаляет турнир, если для него ещё нет заявок и матчей."""
    require_organizer_tournament(request, tournament_id)
    tournaments_operations.delete_organizer_tournament(tournament_id)
    return Status(204, None)


@organizer_router.post(
    "/tournaments/{tournament_id}/open-registration",
    response=api_response(OrganizerTournamentOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_tournament_open_registration",
)
def organizer_tournament_open_registration(request: HttpRequest, tournament_id: int):
    """Переводит черновик турнира в приём заявок."""
    require_organizer_tournament(request, tournament_id)
    return tournaments_operations.open_tournament_registration(tournament_id)


@organizer_router.post(
    "/tournaments/{tournament_id}/start",
    response=api_response(OrganizerTournamentOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_tournament_start",
)
def organizer_tournament_start(request: HttpRequest, tournament_id: int):
    """Начинает турнир и замораживает его регламент."""
    require_organizer_tournament(request, tournament_id)
    return tournaments_operations.start_organizer_tournament(tournament_id)


@organizer_router.post(
    "/tournaments/{tournament_id}/finish",
    response=api_response(OrganizerTournamentOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_tournament_finish",
)
def organizer_tournament_finish(request: HttpRequest, tournament_id: int):
    """Завершает турнир, находящийся в стадии проведения."""
    require_organizer_tournament(request, tournament_id)
    return tournaments_operations.finish_organizer_tournament(tournament_id)


@organizer_router.put(
    "/tournaments/{tournament_id}/regulation",
    response=api_response(OrganizerTournamentOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_regulation_replace",
)
def organizer_regulation_replace(request: HttpRequest, tournament_id: int, payload: RegulationIn):
    """Целиком заменяет регламент турнира до его старта."""
    require_organizer_tournament(request, tournament_id)
    return tournaments_operations.replace_organizer_regulation(tournament_id, payload.regulation)


@organizer_router.get(
    "/tournaments/{tournament_id}/entries",
    response=api_response(OrganizerEntriesOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_entries_list",
)
def organizer_entries_list(request: HttpRequest, tournament_id: int):
    """Возвращает заявки команд в турнире организации-организатора."""
    require_organizer_tournament(request, tournament_id)
    items = tournaments_operations.organizer_entries(tournament_id)
    return {"items": items, "total": len(items)}


@organizer_router.get(
    "/tournaments/{tournament_id}/stages",
    response=api_response(OrganizerStagesOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_stages_list",
)
def organizer_stages_list(request: HttpRequest, tournament_id: int):
    """Возвращает этапы турнира организатора."""
    require_organizer_tournament(request, tournament_id)
    items = tournaments_operations.list_organizer_stages(tournament_id)
    return {"items": items, "total": len(items)}


@organizer_router.post(
    "/tournaments/{tournament_id}/stages",
    response=api_response({201: OrganizerStageOut}),
    operation_id="apps_tournaments_api_routes_organizer_organizer_stage_create",
)
def organizer_stage_create(request: HttpRequest, tournament_id: int, payload: StageWriteIn):
    """Создаёт этап турнира."""
    require_organizer_tournament(request, tournament_id)
    stage = tournaments_operations.create_organizer_stage(tournament_id, payload.model_dump())
    return Status(201, stage)


@organizer_router.patch(
    "/stages/{stage_id}",
    response=api_response(OrganizerStageOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_stage_update",
)
def organizer_stage_update(request: HttpRequest, stage_id: int, payload: StagePatchIn):
    """Изменяет имя, тип или порядок этапа."""
    require_organizer_stage(request, stage_id)
    return tournaments_operations.update_organizer_stage(
        stage_id, payload.model_dump(exclude_unset=True)
    )


@organizer_router.delete(
    "/stages/{stage_id}",
    response=api_response({204: None}),
    operation_id="apps_tournaments_api_routes_organizer_organizer_stage_delete",
)
def organizer_stage_delete(request: HttpRequest, stage_id: int):
    """Удаляет этап, если на него не ссылаются матчи."""
    require_organizer_stage(request, stage_id)
    tournaments_operations.delete_organizer_stage(stage_id)
    return Status(204, None)


@organizer_router.get(
    "/stages/{stage_id}/groups",
    response=api_response(OrganizerGroupsOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_groups_list",
)
def organizer_groups_list(request: HttpRequest, stage_id: int):
    """Возвращает группы группового этапа."""
    require_organizer_stage(request, stage_id)
    items = tournaments_operations.list_organizer_groups(stage_id)
    return {"items": items, "total": len(items)}


@organizer_router.post(
    "/stages/{stage_id}/groups",
    response=api_response({201: OrganizerGroupOut}),
    operation_id="apps_tournaments_api_routes_organizer_organizer_group_create",
)
def organizer_group_create(request: HttpRequest, stage_id: int, payload: GroupWriteIn):
    """Создаёт группу внутри этапа типа groups."""
    require_organizer_stage(request, stage_id)
    group = tournaments_operations.create_organizer_group(stage_id, payload.model_dump())
    return Status(201, group)


@organizer_router.patch(
    "/groups/{group_id}",
    response=api_response(OrganizerGroupOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_group_update",
)
def organizer_group_update(request: HttpRequest, group_id: int, payload: GroupPatchIn):
    """Изменяет название или порядок группы."""
    require_organizer_group(request, group_id)
    return tournaments_operations.update_organizer_group(
        group_id, payload.model_dump(exclude_unset=True)
    )


@organizer_router.delete(
    "/groups/{group_id}",
    response=api_response({204: None}),
    operation_id="apps_tournaments_api_routes_organizer_organizer_group_delete",
)
def organizer_group_delete(request: HttpRequest, group_id: int):
    """Удаляет группу, если на неё не ссылаются матчи."""
    require_organizer_group(request, group_id)
    tournaments_operations.delete_organizer_group(group_id)
    return Status(204, None)


@organizer_router.get(
    "/groups/{group_id}/entries",
    response=api_response(OrganizerGroupEntriesOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_group_entries_list",
)
def organizer_group_entries_list(request: HttpRequest, group_id: int):
    """Возвращает заявки, явно назначенные в группу."""
    require_organizer_group(request, group_id)
    items = tournaments_operations.list_organizer_group_entries(group_id)
    return {"items": items, "total": len(items)}


@organizer_router.put(
    "/groups/{group_id}/entries",
    response=api_response(OrganizerGroupEntriesOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_group_entries_replace",
)
def organizer_group_entries_replace(
    request: HttpRequest, group_id: int, payload: GroupEntriesReplaceIn
):
    """Полностью заменяет список заявок, назначенных в группу."""
    require_organizer_group(request, group_id)
    items = tournaments_operations.replace_organizer_group_entries(group_id, payload.entry_ids)
    return {"items": items, "total": len(items)}


@organizer_router.get(
    "/stages/{stage_id}/rounds",
    response=api_response(OrganizerRoundsOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_rounds_list",
)
def organizer_rounds_list(request: HttpRequest, stage_id: int):
    """Возвращает туры указанного этапа."""
    require_organizer_stage(request, stage_id)
    items = tournaments_operations.list_organizer_rounds(stage_id)
    return {"items": items, "total": len(items)}


@organizer_router.post(
    "/stages/{stage_id}/rounds",
    response=api_response({201: OrganizerRoundOut}),
    operation_id="apps_tournaments_api_routes_organizer_organizer_round_create",
)
def organizer_round_create(request: HttpRequest, stage_id: int, payload: RoundWriteIn):
    """Создаёт тур внутри этапа."""
    require_organizer_stage(request, stage_id)
    round_obj = tournaments_operations.create_organizer_round(stage_id, payload.model_dump())
    return Status(201, round_obj)


@organizer_router.patch(
    "/rounds/{round_id}",
    response=api_response(OrganizerRoundOut),
    operation_id="apps_tournaments_api_routes_organizer_organizer_round_update",
)
def organizer_round_update(request: HttpRequest, round_id: int, payload: RoundPatchIn):
    """Изменяет имя или порядок тура."""
    require_organizer_round(request, round_id)
    return tournaments_operations.update_organizer_round(
        round_id, payload.model_dump(exclude_unset=True)
    )


@organizer_router.delete(
    "/rounds/{round_id}",
    response=api_response({204: None}),
    operation_id="apps_tournaments_api_routes_organizer_organizer_round_delete",
)
def organizer_round_delete(request: HttpRequest, round_id: int):
    """Удаляет тур, если на него не ссылаются матчи."""
    require_organizer_round(request, round_id)
    tournaments_operations.delete_organizer_round(round_id)
    return Status(204, None)
