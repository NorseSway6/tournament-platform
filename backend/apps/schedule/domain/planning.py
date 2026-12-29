from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from apps.common.errors import ConflictError, DomainValidationError


@dataclass(frozen=True)
class MatchSchedule:
    scheduled_at: datetime | None
    duration_min: int

    @property
    def scheduled_end(self) -> datetime | None:
        return (
            self.scheduled_at + timedelta(minutes=self.duration_min) if self.scheduled_at else None
        )


class PlanningPolicy(Protocol):
    def require_distinct_entries(self, home: int, away: int) -> None: ...
    def require_accepted_entries(self, home: int, away: int, accepted: set[int]) -> None: ...
    def require_venue(self, valid: bool) -> None: ...
    def require_movable(self, status: str) -> None: ...
    def require_official_changes(self, status: str) -> None: ...
    def require_unique_officials(self, ids: list[int]) -> None: ...
    def require_active_officials(self, ids: list[int], active_ids: set[int]) -> None: ...
    def require_referee_pool(self, ids: list[int], pool_ids: set[int]) -> None: ...


class MatchPlanningPolicy:
    def require_distinct_entries(self, home: int, away: int) -> None:
        if home == away:
            raise DomainValidationError("Home and away entries must be different")

    def require_accepted_entries(self, home: int, away: int, accepted: set[int]) -> None:
        if accepted != {home, away}:
            raise DomainValidationError(
                "home_entry_id and away_entry_id must reference two distinct accepted "
                "entries in this tournament (use TournamentEntry IDs, not Team IDs)"
            )

    def require_venue(self, valid: bool) -> None:
        if not valid:
            raise DomainValidationError("Venue must belong to the tournament organization")

    def require_movable(self, status: str) -> None:
        if status not in ("scheduled", "lineups_open", "postponed"):
            raise ConflictError(
                "Only scheduled or postponed matches can be moved", code="match_not_movable"
            )

    def require_official_changes(self, status: str) -> None:
        if status not in ("scheduled", "lineups_open"):
            raise ConflictError(
                "Officials can only be changed before the match starts", code="officials_locked"
            )

    def require_unique_officials(self, ids: list[int]) -> None:
        if len(ids) != len(set(ids)):
            raise DomainValidationError("An official can only be assigned once per match")

    def require_active_officials(self, ids: list[int], active_ids: set[int]) -> None:
        if set(ids) != active_ids:
            raise DomainValidationError("Every official_id must belong to an active user")

    def require_referee_pool(self, ids: list[int], pool_ids: set[int]) -> None:
        if set(ids) != pool_ids:
            raise DomainValidationError(
                "Every official must belong to the organization's referee pool"
            )
