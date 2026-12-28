from datetime import date
from typing import TypedDict


class RosterPlayer(TypedDict):
    entry_player_id: int
    player_id: int
    first_name: str
    last_name: str
    middle_name: str
    birth_date: date | None
    number: int
    status: str
    photo_url: str | None


class RosterView(TypedDict):
    entry_id: int
    players: list[RosterPlayer]


class LineupPlayerView(TypedDict):
    entry_player_id: int
    player_id: int
    first_name: str
    last_name: str
    middle_name: str
    number: int
    is_starter: bool
    role: str
    selected: bool
    photo_url: str | None


class LineupView(TypedDict):
    match_id: int
    entry_id: int
    lineup_id: int | None
    status: str
    comment: str
    players: list[LineupPlayerView]


class LineupCheck(TypedDict):
    lineup_id: int
    match_id: int
    entry_id: int
    status: str
    valid: bool
    issues: list[str]
    player_count: int
    starters_count: int
    captains_count: int


class JudgePlayer(TypedDict):
    entry_player_id: int
    player_id: int
    name: str
    number: int
    is_starter: bool | None
    role: str | None
    photo_url: str | None


class JudgeLineup(TypedDict):
    entry_id: int
    team_id: int
    team_name: str
    lineup_id: int | None
    status: str | None
    comment: str
    reject_reason: str
    players: list[JudgePlayer]


class CardReasonOption(TypedDict):
    code: str
    name: str
    card_type: str
    enabled: bool


class JudgeLineups(TypedDict):
    match_id: int
    items: list[JudgeLineup]
    card_reason_options: list[CardReasonOption]


class ParticipantTeam(TypedDict):
    id: int
    name: str
    city: str


class ParticipantsView(TypedDict):
    items: list[ParticipantTeam]
    total: int
