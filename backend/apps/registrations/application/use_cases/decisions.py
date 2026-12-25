from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Protocol

from apps.common.errors import ConflictError, DomainValidationError, NotFoundError


class RegistrationState(Protocol):
    id: int
    status: str


class DecisionRepository(Protocol):
    def lock_entry(self, entry_id: int) -> RegistrationState | None: ...
    def tournament_status(self, entry: RegistrationState) -> str: ...
    def save_entry(self, entry: RegistrationState, status: str, comment: str) -> None: ...
    def lineup(self, lineup_id: int) -> RegistrationState | None: ...
    def save_lineup(self, lineup: RegistrationState, status: str, reason: str) -> None: ...


class RegistrationDecisions:
    def __init__(
        self, repository: DecisionRepository, atomic: Callable[[], AbstractContextManager]
    ):
        self.repository = repository
        self.atomic = atomic

    def decide_entry(
        self, entry_id: int, status: str, decision_comment: str = ""
    ) -> RegistrationState:
        if status not in ("accepted", "rejected"):
            raise DomainValidationError("Entry decision must be accepted or rejected")
        with self.atomic():
            entry = self.repository.lock_entry(entry_id)
            if entry is None:
                raise NotFoundError("Entry not found")
            if entry.status == status:
                return entry
            if entry.status != "pending":
                raise ConflictError("Only pending entries can be decided", code="entry_not_pending")
            if self.repository.tournament_status(entry) not in ("registration", "ongoing"):
                raise ConflictError(
                    "Entries cannot be decided for this tournament", code="entry_decision_closed"
                )
            self.repository.save_entry(entry, status, decision_comment.strip())
            return entry

    def decide_lineup(
        self, lineup_id: int, status: str, reject_reason: str = ""
    ) -> RegistrationState:
        if status not in ("accepted", "rejected"):
            raise DomainValidationError("Lineup decision must be accepted or rejected")
        lineup = self.repository.lineup(lineup_id)
        if lineup is None:
            raise NotFoundError("Lineup not found")
        if lineup.status not in ("submitted", status):
            raise ConflictError(
                "Only submitted lineups can be decided", code="lineup_not_submitted"
            )
        if status == "rejected" and not reject_reason.strip():
            raise DomainValidationError("reject_reason is required when rejecting a lineup")
        self.repository.save_lineup(
            lineup, status, reject_reason.strip() if status == "rejected" else ""
        )
        return lineup
