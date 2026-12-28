from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Protocol, TypedDict
from uuid import UUID

from apps.matches.application.dto import LeaseReleaseResult, OrganizerMatchView
from apps.matches.domain.entities import (
    MATCH_LEASE_SECONDS,
    Match,
    MatchResult,
    validate_technical_result_type,
)


class LeaseResult(TypedDict):
    match_id: int
    lease_token: UUID | None
    expires_at: datetime | None
    expires_in_seconds: int


class MatchStateRepository(Protocol):
    def lock(self, match_id: int) -> Match: ...
    def save(self, match: Match) -> OrganizerMatchView: ...


class MatchLifecycle:
    def __init__(
        self,
        repository: MatchStateRepository,
        atomic: Callable[[], AbstractContextManager],
        clock: Callable[[], datetime],
        new_token: Callable[[], UUID],
    ):
        self.repository = repository
        self.atomic = atomic
        self.clock = clock
        self.new_token = new_token

    def cancel(self, match_id: int) -> OrganizerMatchView:
        with self.atomic():
            match = self.repository.lock(match_id)
            match.cancel()
            return self.repository.save(match)

    def open_lineups(self, match_id: int) -> OrganizerMatchView:
        with self.atomic():
            match = self.repository.lock(match_id)
            match.open_lineups()
            return self.repository.save(match)

    def postpone(self, match_id: int) -> OrganizerMatchView:
        with self.atomic():
            match = self.repository.lock(match_id)
            match.postpone()
            return self.repository.save(match)

    def technical(
        self, match_id: int, home_score: int, away_score: int, result_type: str
    ) -> OrganizerMatchView:
        validate_technical_result_type(result_type)
        with self.atomic():
            match = self.repository.lock(match_id)
            match.technical(MatchResult(home_score, away_score, result_type), self.clock())
            return self.repository.save(match)

    def close(self, match_id: int, home_score: int, away_score: int) -> OrganizerMatchView:
        with self.atomic():
            match = self.repository.lock(match_id)
            match.close(home_score, away_score, self.clock())
            return self.repository.save(match)

    @staticmethod
    def _lease_result(match: Match) -> LeaseResult:
        return {
            "match_id": match.id,
            "lease_token": match.lease.token,
            "expires_at": match.lease.expires_at,
            "expires_in_seconds": MATCH_LEASE_SECONDS,
        }

    def acquire(self, match_id: int, judge_id: int) -> LeaseResult:
        with self.atomic():
            match = self.repository.lock(match_id)
            match.acquire(judge_id, self.new_token(), self.clock())
            self.repository.save(match)
            return self._lease_result(match)

    def renew(self, match_id: int, judge_id: int, lease_token: UUID) -> LeaseResult:
        with self.atomic():
            match = self.repository.lock(match_id)
            match.lease.require(lease_token, judge_id, self.clock())
            match.lease.renew(self.clock())
            self.repository.save(match)
            return self._lease_result(match)

    def release(self, match_id: int, judge_id: int, lease_token: UUID) -> LeaseReleaseResult:
        with self.atomic():
            match = self.repository.lock(match_id)
            match.lease.require(lease_token, judge_id, self.clock())
            match.lease.clear()
            self.repository.save(match)
            return {"match_id": match_id, "released": True}

    def takeover(self, match_id: int, judge_id: int) -> LeaseResult:
        with self.atomic():
            match = self.repository.lock(match_id)
            match.takeover(judge_id, self.new_token(), self.clock())
            self.repository.save(match)
            return self._lease_result(match)

    def confirm(self, match_id: int, judge_id: int, lease_token: UUID) -> OrganizerMatchView:
        with self.atomic():
            match = self.repository.lock(match_id)
            match.lease.require(lease_token, judge_id, self.clock())
            match.confirm(self.clock())
            return self.repository.save(match)
