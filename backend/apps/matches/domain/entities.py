from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from apps.common.errors import ConflictError, DomainValidationError, ResourceLockedError
from apps.matches.domain.enums import EventType, MatchStatus, ResultType

MATCH_LEASE_SECONDS = 90


@dataclass
class MatchLease:
    token: UUID | None
    judge_id: int | None
    expires_at: datetime | None

    def clear(self) -> None:
        self.token = None
        self.judge_id = None
        self.expires_at = None

    def clear_expired(self, now: datetime) -> None:
        if self.expires_at is not None and self.expires_at <= now:
            self.clear()

    def require(self, token: UUID, judge_id: int, now: datetime) -> None:
        if self.token is None or self.expires_at is None or self.expires_at <= now:
            raise ResourceLockedError("Lease is missing or expired", code="lease_expired")
        if self.token != token or self.judge_id != judge_id:
            raise ResourceLockedError("Lease token or owner does not match", code="lease_invalid")

    def renew(self, now: datetime) -> None:
        self.expires_at = now + timedelta(seconds=MATCH_LEASE_SECONDS)


@dataclass
class MatchResult:
    home_score: int | None
    away_score: int | None
    type: str


@dataclass
class Match:
    id: int
    status: str
    home_entry_id: int | None
    away_entry_id: int | None
    result: MatchResult
    lease: MatchLease
    started_at: datetime | None
    finished_at: datetime | None
    confirmed_at: datetime | None

    def require_status(
        self, allowed: tuple[str, ...], message: str, code: str = "match_status_invalid"
    ) -> None:
        if self.status not in allowed:
            raise ConflictError(message, code=code)

    def cancel(self) -> None:
        self.require_status(
            (MatchStatus.SCHEDULED, MatchStatus.LINEUPS_OPEN, MatchStatus.LIVE),
            "Only scheduled, lineups-open, or live matches can be cancelled",
        )
        self.status = MatchStatus.CANCELLED
        self.lease.clear()

    def open_lineups(self) -> None:
        if self.status == MatchStatus.LINEUPS_OPEN:
            return
        self.require_status(
            (MatchStatus.SCHEDULED, MatchStatus.POSTPONED),
            "Only scheduled or postponed matches can open lineups",
        )
        self.status = MatchStatus.LINEUPS_OPEN

    def postpone(self) -> None:
        self.require_status(
            (MatchStatus.SCHEDULED, MatchStatus.LINEUPS_OPEN),
            "Only scheduled or lineups-open matches can be postponed",
        )
        self.status = MatchStatus.POSTPONED
        self.lease.clear()

    def technical(self, result: MatchResult, now: datetime) -> None:
        self.require_status(
            (
                MatchStatus.SCHEDULED,
                MatchStatus.LINEUPS_OPEN,
                MatchStatus.LIVE,
                MatchStatus.POSTPONED,
            ),
            "Technical result cannot be applied in the current match status",
        )
        self.status = MatchStatus.TECHNICAL
        self.result = result
        self.finished_at = now
        self.lease.clear()

    def close(self, home_score: int, away_score: int, now: datetime) -> None:
        self.require_status((MatchStatus.LIVE,), "Only a live match can be closed by an organizer")
        self.status = MatchStatus.FINISHED
        self.result = MatchResult(home_score, away_score, ResultType.PLAYED)
        self.finished_at = now
        self.lease.clear()

    def acquire(self, judge_id: int, token: UUID, now: datetime) -> None:
        self.lease.clear_expired(now)
        if self.lease.token is not None and self.lease.judge_id != judge_id:
            raise ConflictError("Match already has an active lease", code="lease_taken")
        if self.status in (
            MatchStatus.CANCELLED,
            MatchStatus.CONFIRMED,
            MatchStatus.TECHNICAL,
            MatchStatus.POSTPONED,
        ):
            raise ConflictError(
                "This match cannot be leased in its current status", code="lease_status_invalid"
            )
        if self.home_entry_id is None or self.away_entry_id is None:
            raise ConflictError(
                "Both match participants must be assigned before leasing",
                code="participants_missing",
            )
        if self.lease.token is None:
            self.lease.token = token
            self.lease.judge_id = judge_id
        self.lease.renew(now)
        if self.status in (MatchStatus.SCHEDULED, MatchStatus.LINEUPS_OPEN):
            self.status = MatchStatus.LIVE
            self.started_at = self.started_at or now
            self.result.home_score = (
                self.result.home_score if self.result.home_score is not None else 0
            )
            self.result.away_score = (
                self.result.away_score if self.result.away_score is not None else 0
            )
        elif self.status == MatchStatus.LIVE and self.result.home_score is None:
            self.result.home_score = self.result.away_score = 0

    def takeover(self, judge_id: int, token: UUID, now: datetime) -> None:
        self.require_status(
            (MatchStatus.LIVE,), "Only a live match can be taken over", "match_not_live"
        )
        self.lease.clear_expired(now)
        if self.lease.token is not None:
            raise ConflictError(
                "An active lease cannot be taken over; wait for expiry or ask an organizer",
                code="lease_active",
            )
        self.lease.token = token
        self.lease.judge_id = judge_id
        self.lease.renew(now)

    def confirm(self, now: datetime) -> None:
        if self.status != MatchStatus.CONFIRMED:
            self.require_status(
                (MatchStatus.FINISHED,),
                "Only a finished match can be confirmed",
                "match_not_finished",
            )
            self.status = MatchStatus.CONFIRMED
            self.confirmed_at = now
        self.lease.renew(now)

    def record_score(self, score: tuple[int, int], event_type: str, now: datetime) -> None:
        self.result.home_score, self.result.away_score = score
        if event_type == EventType.FINISH:
            self.status = MatchStatus.FINISHED
            self.finished_at = now

    def correct_score(
        self, score: tuple[int, int], target_type: str, replacement_type: str | None, now: datetime
    ) -> None:
        self.result.home_score, self.result.away_score = score
        if target_type == EventType.FINISH or replacement_type == EventType.FINISH:
            if replacement_type == EventType.FINISH:
                self.status = (
                    MatchStatus.CONFIRMED
                    if self.status == MatchStatus.CONFIRMED
                    else MatchStatus.FINISHED
                )
                self.finished_at = self.finished_at or now
            else:
                self.status = MatchStatus.LIVE
                self.finished_at = None
                self.confirmed_at = None


def validate_technical_result_type(result_type: str) -> None:
    if result_type not in (ResultType.TECH_WIN_HOME, ResultType.TECH_WIN_AWAY, ResultType.WALKOVER):
        raise DomainValidationError("result_type must be tech_win_home, tech_win_away, or walkover")
