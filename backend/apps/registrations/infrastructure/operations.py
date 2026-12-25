"""Django-реализация публичных операций модуля."""

from apps.registrations.application.use_cases.decisions import RegistrationDecisions
from apps.registrations.infrastructure.db.selectors import (
    accepted_participants,
    entry_tournament_id,
    lineup_match_id,
)
from apps.registrations.infrastructure.db.workflows.entries import (
    create_captain_tournament_entry,
    get_captain_entry_players,
    update_captain_entry_players,
)
from apps.registrations.infrastructure.db.workflows.judge_lineups import get_match_lineups_for_judge
from apps.registrations.infrastructure.db.workflows.lineups import (
    check_captain_lineup,
    get_captain_match_lineup,
    submit_captain_match_lineup,
    update_captain_match_lineup,
)
from apps.teams.infrastructure.db.workflows.photos import update_captain_player_photo


class DjangoRegistrationsOperations:
    def __init__(self, decisions: RegistrationDecisions):
        self.decide_organizer_entry = decisions.decide_entry
        self.decide_organizer_match_lineup = decisions.decide_lineup

    check_captain_lineup = staticmethod(check_captain_lineup)
    create_captain_tournament_entry = staticmethod(create_captain_tournament_entry)
    get_captain_entry_players = staticmethod(get_captain_entry_players)
    get_captain_match_lineup = staticmethod(get_captain_match_lineup)
    get_match_lineups_for_judge = staticmethod(get_match_lineups_for_judge)
    submit_captain_match_lineup = staticmethod(submit_captain_match_lineup)
    update_captain_entry_players = staticmethod(update_captain_entry_players)
    update_captain_match_lineup = staticmethod(update_captain_match_lineup)
    update_captain_player_photo = staticmethod(update_captain_player_photo)

    entry_tournament_id = staticmethod(entry_tournament_id)
    lineup_match_id = staticmethod(lineup_match_id)
    accepted_participants = staticmethod(accepted_participants)
