"""Интерфейс операций модуля для HTTP и межмодульных потребителей."""

from typing import BinaryIO, Protocol

from apps.registrations.application.decision_dto import EntryDecision, LineupDecision
from apps.registrations.application.read_dto import (
    JudgeLineups,
    LineupCheck,
    LineupView,
    ParticipantsView,
    RosterView,
)
from apps.registrations.application.use_cases.entries import CreatedEntry


class RegistrationsOperations(Protocol):
    def check_captain_lineup(self, captain_id: int, lineup_id: int) -> LineupCheck: ...

    def create_captain_tournament_entry(
        self, captain_id: int, tournament_id: int, team_id: int
    ) -> CreatedEntry: ...

    def decide_organizer_entry(
        self, entry_id: int, status: str, decision_comment: str = ""
    ) -> EntryDecision: ...

    def decide_organizer_match_lineup(
        self, lineup_id: int, status: str, reject_reason: str = ""
    ) -> LineupDecision: ...

    def get_captain_entry_players(self, captain_id: int, entry_id: int) -> RosterView: ...

    def get_captain_match_lineup(self, captain_id: int, match_id: int) -> LineupView: ...

    def get_match_lineups_for_judge(self, match_id: int) -> JudgeLineups: ...

    def submit_captain_match_lineup(self, captain_id: int, match_id: int) -> LineupCheck: ...

    def update_captain_entry_players(
        self, captain_id: int, entry_id: int, players: list[dict]
    ) -> RosterView: ...

    def update_captain_match_lineup(
        self, captain_id: int, match_id: int, players: list[dict], comment: str = ""
    ) -> LineupView: ...

    def update_captain_player_photo(
        self, captain_id: int, entry_id: int, entry_player_id: int, upload: BinaryIO | None
    ) -> str | None: ...

    def entry_tournament_id(self, entry_id: int) -> int | None: ...
    def lineup_match_id(self, lineup_id: int) -> int | None: ...
    def accepted_participants(self, tournament_id: int) -> ParticipantsView: ...
