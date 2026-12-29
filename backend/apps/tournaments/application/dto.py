from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class OrganizationSummary:
    id: int
    name: str
    slug: str
    timezone: str


@dataclass(frozen=True)
class StageItem:
    id: int
    stage_id: int
    ord: int
    name: str


@dataclass(frozen=True)
class StageSummary:
    id: int
    tournament_id: int
    name: str
    kind: str
    ord: int
    groups: list[StageItem]
    rounds: list[StageItem]


@dataclass(frozen=True)
class TournamentRecord:
    id: int
    organization_id: int
    slug: str
    name: str
    season: str
    status: str
    visibility: str
    regulation: dict
    registration_deadline: datetime | None
    starts_on: date | None
    ends_on: date | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class PublicTournament(TournamentRecord):
    organization: OrganizationSummary
    stages: list[StageSummary]


@dataclass(frozen=True)
class TournamentPage:
    items: list[PublicTournament]
    total: int
    page: int
    page_size: int


@dataclass(frozen=True)
class GroupEntryView:
    entry_id: int
    team_id: int
    team_name: str
    status: str


@dataclass(frozen=True)
class TeamSummary:
    id: int
    name: str
    city: str


@dataclass(frozen=True)
class CaptainSummary:
    id: int
    name: str


@dataclass(frozen=True)
class OrganizerEntryView:
    id: int
    tournament_id: int
    team_id: int
    team: TeamSummary
    captain: CaptainSummary | None
    submitted_at: datetime
    player_count: int
    decision_comment: str
    status: str
