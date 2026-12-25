"""Django-реализация публичных операций модуля."""

from apps.tournaments.application.use_cases.lifecycle import TournamentLifecycle
from apps.tournaments.infrastructure.db.selectors import get_public_tournament, public_tournaments
from apps.tournaments.infrastructure.db.workflows.structure import (
    create_organizer_group,
    create_organizer_round,
    create_organizer_stage,
    delete_organizer_group,
    delete_organizer_round,
    delete_organizer_stage,
    list_organizer_group_entries,
    list_organizer_groups,
    list_organizer_rounds,
    list_organizer_stages,
    replace_organizer_group_entries,
    update_organizer_group,
    update_organizer_round,
    update_organizer_stage,
)
from apps.tournaments.infrastructure.db.workflows.tournaments import (
    create_organizer_tournament,
    delete_organizer_tournament,
    get_organizer_tournament,
    list_organizer_tournaments,
    organizer_entries,
    update_organizer_tournament,
)


class DjangoTournamentsOperations:
    def __init__(self, lifecycle: TournamentLifecycle):
        self.replace_organizer_regulation = lifecycle.replace_regulation
        self.open_tournament_registration = lifecycle.open_registration
        self.start_organizer_tournament = lifecycle.start
        self.finish_organizer_tournament = lifecycle.finish

    create_organizer_group = staticmethod(create_organizer_group)
    create_organizer_round = staticmethod(create_organizer_round)
    create_organizer_stage = staticmethod(create_organizer_stage)
    create_organizer_tournament = staticmethod(create_organizer_tournament)
    delete_organizer_group = staticmethod(delete_organizer_group)
    delete_organizer_round = staticmethod(delete_organizer_round)
    delete_organizer_stage = staticmethod(delete_organizer_stage)
    delete_organizer_tournament = staticmethod(delete_organizer_tournament)
    get_organizer_tournament = staticmethod(get_organizer_tournament)
    get_public_tournament = staticmethod(get_public_tournament)
    list_organizer_group_entries = staticmethod(list_organizer_group_entries)
    list_organizer_groups = staticmethod(list_organizer_groups)
    list_organizer_rounds = staticmethod(list_organizer_rounds)
    list_organizer_stages = staticmethod(list_organizer_stages)
    list_organizer_tournaments = staticmethod(list_organizer_tournaments)
    organizer_entries = staticmethod(organizer_entries)
    public_tournaments = staticmethod(public_tournaments)
    replace_organizer_group_entries = staticmethod(replace_organizer_group_entries)
    update_organizer_group = staticmethod(update_organizer_group)
    update_organizer_round = staticmethod(update_organizer_round)
    update_organizer_stage = staticmethod(update_organizer_stage)
    update_organizer_tournament = staticmethod(update_organizer_tournament)
