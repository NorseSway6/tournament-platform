from dataclasses import dataclass


@dataclass(frozen=True)
class EntryDecision:
    id: int
    tournament_id: int
    team_id: int
    status: str
    decision_comment: str
    tournament_status: str


@dataclass(frozen=True)
class LineupDecision:
    id: int
    match_id: int
    entry_id: int
    status: str
    reject_reason: str
