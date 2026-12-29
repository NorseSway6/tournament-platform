"""Django-реализация публичных операций модуля."""

from apps.tournaments.application.dto import PublicTournament, TournamentPage
from apps.tournaments.application.use_cases.group_assignments import GroupAssignmentUseCases
from apps.tournaments.application.use_cases.lifecycle import TournamentLifecycle
from apps.tournaments.application.use_cases.management import TournamentManagement
from apps.tournaments.infrastructure.db.projections.read import (
    organizer_entry,
    public_tournament,
    stage_item,
    stage_summary,
    tournament_record,
)
from apps.tournaments.infrastructure.db.queries.organizer import (
    get_organizer_tournament,
    list_organizer_tournaments,
    organizer_entries,
)
from apps.tournaments.infrastructure.db.queries.public import (
    get_public_tournament,
    public_tournaments,
)
from apps.tournaments.infrastructure.db.repository.structure import (
    create_organizer_group,
    create_organizer_round,
    create_organizer_stage,
    delete_organizer_group,
    delete_organizer_round,
    delete_organizer_stage,
    list_organizer_groups,
    list_organizer_rounds,
    list_organizer_stages,
    update_organizer_group,
    update_organizer_round,
    update_organizer_stage,
)


class DjangoTournamentsOperations:
    def __init__(
        self,
        lifecycle: TournamentLifecycle,
        groups: GroupAssignmentUseCases,
        management: TournamentManagement,
    ):
        self.create_organizer_tournament = management.create
        self.update_organizer_tournament = management.update
        self.delete_organizer_tournament = management.delete
        self.list_organizer_group_entries = groups.list
        self.replace_organizer_group_entries = groups.replace
        self.replace_organizer_regulation = lifecycle.replace_regulation
        self.open_tournament_registration = lifecycle.open_registration
        self.start_organizer_tournament = lifecycle.start
        self.finish_organizer_tournament = lifecycle.finish

    delete_organizer_group = staticmethod(delete_organizer_group)
    delete_organizer_round = staticmethod(delete_organizer_round)
    delete_organizer_stage = staticmethod(delete_organizer_stage)

    @staticmethod
    def public_tournaments(
        status=None, stage_kind=None, search=None, *, page=1, page_size=20
    ) -> TournamentPage:
        rows = public_tournaments(status, stage_kind, search)
        total = rows.count()
        return TournamentPage(
            [public_tournament(row) for row in rows[(page - 1) * page_size : page * page_size]],
            total,
            page,
            page_size,
        )

    @staticmethod
    def get_public_tournament(tournament_id) -> PublicTournament | None:
        row = get_public_tournament(tournament_id)
        return public_tournament(row) if row else None

    @staticmethod
    def get_organizer_tournament(tournament_id):
        return tournament_record(get_organizer_tournament(tournament_id))

    @staticmethod
    def list_organizer_tournaments(organization_id, user_id):
        return [
            tournament_record(row) for row in list_organizer_tournaments(organization_id, user_id)
        ]

    @staticmethod
    def organizer_entries(tournament_id):
        return [organizer_entry(row) for row in organizer_entries(tournament_id)]

    @staticmethod
    def create_organizer_stage(tournament_id, data):
        return stage_summary(create_organizer_stage(tournament_id, data))

    @staticmethod
    def update_organizer_stage(stage_id, data):
        return stage_summary(update_organizer_stage(stage_id, data))

    @staticmethod
    def list_organizer_stages(tournament_id):
        return [stage_summary(row) for row in list_organizer_stages(tournament_id)]

    @staticmethod
    def create_organizer_round(stage_id, data):
        return stage_item(create_organizer_round(stage_id, data))

    @staticmethod
    def update_organizer_round(round_id, data):
        return stage_item(update_organizer_round(round_id, data))

    @staticmethod
    def list_organizer_rounds(stage_id):
        return [stage_item(row) for row in list_organizer_rounds(stage_id)]

    @staticmethod
    def create_organizer_group(stage_id, data):
        return stage_item(create_organizer_group(stage_id, data))

    @staticmethod
    def update_organizer_group(group_id, data):
        return stage_item(update_organizer_group(group_id, data))

    @staticmethod
    def list_organizer_groups(stage_id):
        return [stage_item(row) for row in list_organizer_groups(stage_id)]
