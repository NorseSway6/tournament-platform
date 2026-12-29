"""Django-реализация публичных операций модуля."""

from apps.registrations.application.use_cases.decisions import RegistrationDecisions
from apps.registrations.application.use_cases.entries import EntryUseCases
from apps.registrations.application.use_cases.lineups import LineupUseCases
from apps.registrations.infrastructure.db.queries.entries import (
    accepted_participants,
    entry_tournament_id,
    lineup_match_id,
)
from apps.registrations.infrastructure.db.queries.judge_lineups import get_match_lineups_for_judge
from apps.teams.application.photos import CaptainPlayerPhotos


class DjangoRegistrationsOperations:
    def __init__(
        self,
        decisions: RegistrationDecisions,
        lineups: LineupUseCases,
        entries: EntryUseCases,
        photos: CaptainPlayerPhotos,
    ):
        self.update_captain_player_photo = photos.update
        self.check_captain_lineup = lineups.check
        self.get_captain_match_lineup = lineups.get
        self.submit_captain_match_lineup = lineups.submit
        self.update_captain_match_lineup = lineups.update
        self.create_captain_tournament_entry = entries.create
        self.get_captain_entry_players = entries.get_roster
        self.update_captain_entry_players = entries.update_roster
        self.decide_organizer_entry = decisions.decide_entry
        self.decide_organizer_match_lineup = decisions.decide_lineup

    get_match_lineups_for_judge = staticmethod(get_match_lineups_for_judge)

    entry_tournament_id = staticmethod(entry_tournament_id)
    lineup_match_id = staticmethod(lineup_match_id)
    accepted_participants = staticmethod(accepted_participants)
