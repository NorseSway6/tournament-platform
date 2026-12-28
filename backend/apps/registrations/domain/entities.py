from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from apps.common.errors import ConflictError, DomainValidationError, ForbiddenError


class EntryStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class LineupStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


APPLIED_LINEUP_STATUSES = (LineupStatus.SUBMITTED, LineupStatus.ACCEPTED)


@dataclass(frozen=True)
class RegistrationWindow:
    tournament_status: str
    deadline: datetime | None

    def require_open(self, now: datetime) -> None:
        if self.tournament_status != "registration":
            raise ConflictError("Tournament is not accepting entries", code="registration_closed")
        if self.deadline is not None and self.deadline < now:
            raise ConflictError(
                "Tournament registration deadline has passed", code="registration_deadline_passed"
            )


@dataclass
class TournamentEntry:
    id: int
    status: str

    def require_roster_editable(self, window: RegistrationWindow, now: datetime) -> None:
        if self.status not in (EntryStatus.PENDING, EntryStatus.ACCEPTED):
            raise ConflictError("Players cannot be changed for this entry", code="roster_closed")
        if window.tournament_status != "registration":
            raise ConflictError(
                "Roster can only be changed during registration", code="roster_closed"
            )
        if window.deadline is not None and window.deadline < now:
            raise ConflictError("Roster registration deadline has passed", code="roster_closed")

    def require_decidable(self) -> None:
        if self.status != EntryStatus.PENDING:
            raise ConflictError("Only pending entries can be decided", code="entry_not_pending")

    def decide(self, status: str, tournament_status: str) -> None:
        self.require_decidable()
        if tournament_status not in ("registration", "ongoing"):
            raise ConflictError(
                "Entries cannot be decided for this tournament", code="entry_decision_closed"
            )
        self.status = status


@dataclass(frozen=True)
class EntryPlayer:
    id: int
    status: str
    number: int

    @property
    def is_active(self) -> bool:
        return self.status == "active"


@dataclass
class MatchLineup:
    id: int
    status: str

    @property
    def is_applied(self) -> bool:
        return self.status in APPLIED_LINEUP_STATUSES

    def require_editable(self) -> None:
        if self.status not in (LineupStatus.DRAFT, LineupStatus.REJECTED):
            raise ConflictError(
                "Only a draft or rejected lineup can be edited", code="lineup_not_editable"
            )

    def require_submittable(self) -> None:
        if self.status not in (LineupStatus.DRAFT, LineupStatus.REJECTED):
            raise ConflictError(
                "Only a draft or rejected lineup can be submitted", code="lineup_not_submittable"
            )

    def submit(self, issues: list[str]) -> None:
        self.require_submittable()
        if issues:
            raise DomainValidationError("Lineup is incomplete: " + "; ".join(issues))
        self.status = LineupStatus.SUBMITTED

    def decide(self, status: str, reason: str) -> str:
        if self.status not in (LineupStatus.SUBMITTED, status):
            raise ConflictError(
                "Only submitted lineups can be decided", code="lineup_not_submitted"
            )
        if status == LineupStatus.REJECTED and not reason.strip():
            raise DomainValidationError("reject_reason is required when rejecting a lineup")
        self.status = status
        return reason.strip() if status == LineupStatus.REJECTED else ""


class RosterPolicy(Protocol):
    def require_player_owner(
        self, captain_id: int, user_id: int | None, creator_id: int | None, existing_member: bool
    ) -> None: ...
    def require_available(self, already_active: bool) -> None: ...


class RegistrationRosterPolicy:
    def require_player_owner(
        self, captain_id: int, user_id: int | None, creator_id: int | None, existing_member: bool
    ) -> None:
        if user_id is not None:
            if user_id != captain_id:
                raise ForbiddenError(
                    "A player linked to another user cannot be added", code="player_not_owned"
                )
        elif creator_id is not None:
            if creator_id != captain_id:
                raise ForbiddenError(
                    "A player created by another captain cannot be added", code="player_not_owned"
                )
        elif not existing_member:
            raise ForbiddenError(
                "A player profile without an owner cannot be added", code="player_not_owned"
            )

    def require_available(self, already_active: bool) -> None:
        if already_active:
            raise ConflictError(
                "A player can only be active in one entry per tournament",
                code="player_already_in_tournament",
            )


def require_lineups_open(match_status: str) -> None:
    if match_status != "lineups_open":
        raise ConflictError(
            "Lineups can only be changed while lineup submission is open", code="lineup_closed"
        )


def validate_lineup_members(ids: list[int], active_ids: set[int]) -> None:
    if len(ids) != len(set(ids)):
        raise DomainValidationError("Each roster player can appear only once")
    if set(ids) != active_ids:
        raise DomainValidationError("Every lineup player must be active in this team entry")


def validate_decision(status: str, subject: str) -> None:
    if status not in ("accepted", "rejected"):
        raise DomainValidationError(f"{subject} decision must be accepted or rejected")


@dataclass(frozen=True)
class MatchLineupPlayer:
    entry_player_id: int
    entry_id: int
    is_starter: bool
    role: str

    def belongs_to_entry(self, entry_id: int) -> bool:
        return self.entry_id == entry_id


def lineup_entry_error(
    entry_id: int,
    entry_tournament_id: int,
    match_tournament_id: int,
    participant_ids: set[int | None],
) -> str | None:
    if entry_tournament_id != match_tournament_id:
        return "Entry must belong to the match tournament."
    if entry_id not in participant_ids:
        return "Entry must be one of the match participants."
    return None
