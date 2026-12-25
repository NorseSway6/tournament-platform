from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class EntrySnapshot:
    id: int
    team_name: str


@dataclass(frozen=True)
class PlayerSnapshot:
    id: int
    player_id: int
    number: int
    name: str


@dataclass(frozen=True)
class MatchSnapshot:
    id: int
    home_entry_id: int | None
    away_entry_id: int | None
    home_entry: EntrySnapshot | None
    away_entry: EntrySnapshot | None


@dataclass(frozen=True)
class EventSnapshot:
    id: UUID
    entry_id: int | None
    type: str
    shot_outcome: str | None
    player: PlayerSnapshot | None
    assistant_id: int | None
    assistant: PlayerSnapshot | None
    goalkeeper: PlayerSnapshot | None
    linked_event_id: UUID | None
    restart_kind: str | None
    number: int | None
    minute: int | None
