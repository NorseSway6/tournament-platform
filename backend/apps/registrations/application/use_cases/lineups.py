from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Protocol

from apps.common.errors import ConflictError, ForbiddenError, NotFoundError
from apps.registrations.application.read_dto import LineupCheck, LineupView
from apps.registrations.domain.entities import (
    MatchLineup,
    require_lineups_open,
    validate_lineup_members,
)
from apps.registrations.domain.policies import check_lineup


@dataclass(frozen=True)
class Participant:
    entry_id: int
    captain_id: int


@dataclass(frozen=True)
class LineupRecord:
    id: int
    match_id: int
    entry_id: int
    captain_id: int
    match_status: str
    status: str


class LineupRepository(Protocol):
    def participants(self, match_id: int) -> list[Participant] | None: ...
    def lock_match_status(self, match_id: int) -> str: ...
    def find(self, match_id: int, entry_id: int) -> LineupRecord | None: ...
    def lock_or_create(self, match_id: int, entry_id: int) -> LineupRecord: ...
    def by_id(self, lineup_id: int, *, lock: bool = False) -> LineupRecord | None: ...
    def active_numbers(self, entry_id: int, ids: list[int]) -> dict[int, int]: ...
    def replace_players(
        self, lineup_id: int, players: list[dict], numbers: dict[int, int]
    ) -> None: ...
    def save_draft(self, lineup_id: int, comment: str) -> None: ...
    def save_submission(self, lineup_id: int, status: str) -> None: ...
    def slots(self, lineup_id: int) -> list[tuple[bool, str, str]]: ...
    def payload(self, match_id: int, entry_id: int, lineup_id: int | None) -> LineupView: ...


class LineupUseCases:
    def __init__(self, repository: LineupRepository, atomic: Callable[[], AbstractContextManager]):
        self.repository = repository
        self.atomic = atomic

    def _entry(self, match_id: int, captain_id: int) -> int:
        participants = self.repository.participants(match_id)
        if participants is None:
            raise NotFoundError("Match not found")
        entries = [item.entry_id for item in participants if item.captain_id == captain_id]
        if not entries:
            raise ForbiddenError("This user does not own a team in this match")
        if len(entries) > 1:
            raise ConflictError(
                "The captain owns both teams; lineup is ambiguous", code="lineup_ambiguous"
            )
        return entries[0]

    def _owned(self, lineup_id: int, captain_id: int, *, lock: bool = False) -> LineupRecord:
        lineup = self.repository.by_id(lineup_id, lock=lock)
        if lineup is None:
            raise NotFoundError("Lineup not found")
        if lineup.captain_id != captain_id:
            raise ForbiddenError("This user does not own this lineup")
        return lineup

    def get(self, captain_id: int, match_id: int) -> LineupView:
        entry_id = self._entry(match_id, captain_id)
        lineup = self.repository.find(match_id, entry_id)
        return self.repository.payload(match_id, entry_id, lineup.id if lineup else None)

    def update(
        self, captain_id: int, match_id: int, players: list[dict], comment: str = ""
    ) -> LineupView:
        with self.atomic():
            entry_id = self._entry(match_id, captain_id)
            require_lineups_open(self.repository.lock_match_status(match_id))
            lineup = self.repository.lock_or_create(match_id, entry_id)
            MatchLineup(lineup.id, lineup.status).require_editable()
            ids = [player["entry_player_id"] for player in players]
            numbers = self.repository.active_numbers(entry_id, ids)
            validate_lineup_members(ids, set(numbers))
            self.repository.replace_players(lineup.id, players, numbers)
            self.repository.save_draft(lineup.id, comment.strip())
            return self.repository.payload(match_id, entry_id, lineup.id)

    def _check(self, lineup: LineupRecord) -> LineupCheck:
        slots = self.repository.slots(lineup.id)
        starters, captains, issues = check_lineup(slots)
        return {
            "lineup_id": lineup.id,
            "match_id": lineup.match_id,
            "entry_id": lineup.entry_id,
            "status": lineup.status,
            "valid": not issues,
            "issues": issues,
            "player_count": len(slots),
            "starters_count": starters,
            "captains_count": captains,
        }

    def check(self, captain_id: int, lineup_id: int) -> LineupCheck:
        return self._check(self._owned(lineup_id, captain_id))

    def submit(self, captain_id: int, match_id: int) -> LineupCheck:
        entry_id = self._entry(match_id, captain_id)
        lineup = self.repository.find(match_id, entry_id)
        if lineup is None:
            raise ConflictError("Save a lineup before submitting it", code="lineup_missing")
        with self.atomic():
            lineup = self._owned(lineup.id, captain_id, lock=True)
            require_lineups_open(lineup.match_status)
            state = MatchLineup(lineup.id, lineup.status)
            state.require_submittable()
            result = self._check(lineup)
            state.submit(result["issues"])
            self.repository.save_submission(lineup.id, state.status)
            result["status"] = state.status
            return result
