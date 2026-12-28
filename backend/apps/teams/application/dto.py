from dataclasses import dataclass


@dataclass(frozen=True)
class PersonView:
    id: int
    name: str


@dataclass(frozen=True)
class TeamRecord:
    id: int
    name: str
    city: str
    captain_id: int
    captain: PersonView


@dataclass(frozen=True)
class TournamentMembership:
    id: int
    slug: str
    name: str
    status: str


@dataclass(frozen=True)
class PublicRosterPlayer:
    id: int
    first_name: str
    last_name: str
    middle_name: str
    number: int
    photo_url: str | None


@dataclass(frozen=True)
class TeamMembership(TournamentMembership):
    entry_status: str
    players: list[PublicRosterPlayer]


@dataclass(frozen=True)
class PublicTeam(TeamRecord):
    tournaments: list[TeamMembership]


@dataclass(frozen=True)
class PlayerEntry:
    entry_id: int
    number: int
    status: str
    team: PersonView
    tournament: TournamentMembership


@dataclass(frozen=True)
class PublicPlayer:
    id: int
    first_name: str
    last_name: str
    middle_name: str
    full_name: str
    photo_url: str | None
    entries: list[PlayerEntry]
