from dataclasses import dataclass
from typing import Protocol

from apps.matches.application.dto import OrganizerMatchView


@dataclass(frozen=True)
class ScheduleMatchState:
    id: int
    status: str
    organization_id: int


class MatchScheduleWriter(Protocol):
    def lock(self, match_id: int) -> ScheduleMatchState: ...
    def create(self, tournament_id: int, data: dict) -> OrganizerMatchView: ...
    def reschedule(self, match_id: int, changes: dict) -> OrganizerMatchView: ...
