from dataclasses import dataclass
from datetime import datetime
from typing import TypedDict


class EntryContext(TypedDict):
    id: int
    tournament_id: int
    tournament_name: str
    status: str


class TeamContext(TypedDict):
    id: int
    name: str
    city: str
    entries: list[EntryContext]


class TournamentContext(TypedDict):
    id: int
    slug: str
    name: str
    status: str


class OrganizationContext(TypedDict):
    id: int
    slug: str
    name: str
    city: str
    timezone: str
    tournaments: list[TournamentContext]


class MatchContext(TypedDict):
    id: int
    tournament_id: int
    tournament_name: str
    status: str
    scheduled_at: datetime | None


@dataclass(frozen=True)
class Profile:
    id: int
    username: str
    display_name: str
    first_name: str
    last_name: str
    avatar_url: str | None
    is_admin: bool
