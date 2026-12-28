from dataclasses import dataclass
from datetime import datetime
from typing import TypedDict
from uuid import UUID


@dataclass(frozen=True)
class TeamView:
    id: int
    name: str
    city: str


@dataclass(frozen=True)
class EntryView:
    id: int
    status: str
    team: TeamView


@dataclass(frozen=True)
class TournamentView:
    id: int
    slug: str
    name: str
    timezone: str


@dataclass(frozen=True)
class StageView:
    id: int
    name: str
    kind: str
    ord: int


@dataclass(frozen=True)
class OrderedView:
    id: int
    name: str
    ord: int


@dataclass(frozen=True)
class VenueView:
    id: int
    name: str
    address: str


@dataclass(frozen=True)
class EventPlayerView:
    id: int
    player_id: int
    name: str
    number: int
    photo_url: str | None


@dataclass(frozen=True)
class EventView:
    id: UUID
    seq: int
    device_id: UUID | None
    client_seq: int | None
    type: str
    entry_id: int | None
    player: EventPlayerView | None
    related_player_id: int | None
    assistant: EventPlayerView | None
    goalkeeper: EventPlayerView | None
    linked_event_id: UUID | None
    shot_outcome: str | None
    goal_kind: str | None
    restart_kind: str | None
    shootout_number: int | None
    card_reason: str | None
    reason_note: str
    derived_from_event_id: UUID | None
    period: str | None
    clock_ms: int | None
    minute: int | None
    second: int | None
    client_created_at: datetime | None
    created_at: datetime
    target_event_id: UUID | None
    needs_review: bool
    source: str
    voided: bool


@dataclass(frozen=True)
class LineupPlayerView:
    entry_player_id: int
    player_id: int
    first_name: str
    last_name: str
    middle_name: str
    number: int
    is_starter: bool
    role: str
    photo_url: str | None


@dataclass(frozen=True)
class MatchCard:
    id: int
    tournament: TournamentView
    stage: StageView
    round: OrderedView | None
    group: OrderedView | None
    home_entry: EntryView | None
    away_entry: EntryView | None
    venue: VenueView | None
    scheduled_at: datetime | None
    scheduled_end: datetime | None
    duration_min: int
    status: str
    result_type: str
    home_score: int | None
    away_score: int | None
    started_at: datetime | None
    finished_at: datetime | None
    confirmed_at: datetime | None


@dataclass(frozen=True)
class MatchDetail(MatchCard):
    events: list[EventView]
    home_lineup: list[LineupPlayerView]
    away_lineup: list[LineupPlayerView]


@dataclass(frozen=True)
class MatchPage:
    items: list[MatchCard]
    total: int
    page: int
    page_size: int


@dataclass(frozen=True)
class MatchIdentity:
    id: int


@dataclass(frozen=True)
class OrganizerMatchView:
    id: int
    tournament_id: int
    stage_id: int
    round_id: int | None
    group_id: int | None
    home_entry_id: int | None
    away_entry_id: int | None
    venue_id: int | None
    scheduled_at: datetime | None
    scheduled_end: datetime | None
    duration_min: int
    status: str
    result_type: str
    home_score: int | None
    away_score: int | None
    finished_at: datetime | None
    confirmed_at: datetime | None


class EventFeed(TypedDict):
    match_id: int
    after_seq: int
    last_seq: int
    items: list[EventView]


class BatchResult(TypedDict):
    items: list[EventView]
    home_score: int | None
    away_score: int | None
    last_seq: int


class LeaseReleaseResult(TypedDict):
    match_id: int
    released: bool
