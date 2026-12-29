from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Protocol

from apps.common.errors import NotFoundError
from apps.registrations.application.decision_dto import EntryDecision, LineupDecision
from apps.registrations.domain.entities import MatchLineup, TournamentEntry, validate_decision


class DecisionRepository(Protocol):
    def lock_entry(self, entry_id: int) -> EntryDecision | None: ...
    def save_entry(self, entry_id: int, status: str, comment: str) -> EntryDecision: ...
    def lineup(self, lineup_id: int) -> LineupDecision | None: ...
    def save_lineup(self, lineup_id: int, status: str, reason: str) -> LineupDecision: ...


class RegistrationDecisions:
    def __init__(
        self, repository: DecisionRepository, atomic: Callable[[], AbstractContextManager]
    ):
        self.repository = repository
        self.atomic = atomic

    def decide_entry(self, entry_id: int, status: str, decision_comment: str = "") -> EntryDecision:
        validate_decision(status, "Entry")
        with self.atomic():
            entry = self.repository.lock_entry(entry_id)
            if entry is None:
                raise NotFoundError("Entry not found")
            if entry.status == status:
                return entry
            state = TournamentEntry(entry.id, entry.status)
            state.require_decidable()
            state.decide(status, entry.tournament_status)
            return self.repository.save_entry(entry.id, state.status, decision_comment.strip())

    def decide_lineup(self, lineup_id: int, status: str, reject_reason: str = "") -> LineupDecision:
        validate_decision(status, "Lineup")
        lineup = self.repository.lineup(lineup_id)
        if lineup is None:
            raise NotFoundError("Lineup not found")
        state = MatchLineup(lineup.id, lineup.status)
        reason = state.decide(status, reject_reason)
        return self.repository.save_lineup(lineup.id, state.status, reason)
