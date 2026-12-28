"""Интерфейс операций модуля для HTTP и межмодульных потребителей."""

from datetime import date
from typing import Any, Protocol
from uuid import UUID
from zoneinfo import ZoneInfo

from apps.identity_access.application.dto import AuthenticatedUser
from apps.matches.application.dto import (
    BatchResult,
    EventFeed,
    LeaseReleaseResult,
    MatchCard,
    MatchDetail,
    MatchIdentity,
    MatchPage,
    OrganizerMatchView,
)
from apps.matches.application.use_cases.append_event import AppendResult
from apps.matches.application.use_cases.correct_event import CorrectionResult
from apps.matches.application.use_cases.lifecycle import LeaseResult


class MatchesOperations(Protocol):
    def acquire_match_lease(self, match_id: int, judge_id: int) -> LeaseResult: ...

    def append_match_event(
        self, match_id: int, judge_id: int, event_data: dict[str, Any]
    ) -> tuple[AppendResult, bool]: ...

    def append_match_events(
        self, match_id: int, judge_id: int, events_data: list[dict[str, Any]], lease_token: UUID
    ) -> tuple[BatchResult, bool]: ...

    def assigned_match_ids(self, user_id: int) -> set[int]: ...

    def cancel_organizer_match(self, match_id: int) -> OrganizerMatchView: ...

    def close_organizer_live_match(
        self, match_id: int, home_score: int, away_score: int
    ) -> OrganizerMatchView: ...

    def confirm_match(
        self, match_id: int, judge_id: int, lease_token: UUID
    ) -> OrganizerMatchView: ...

    def correct_organizer_match_event(
        self,
        match_id: int,
        actor_user_id: int,
        event_id: UUID,
        action: str,
        replacement: dict[str, Any] | None,
        reason: str,
    ) -> CorrectionResult: ...

    def get_match_event_feed(
        self, match_id: int, after_seq: int, user: AuthenticatedUser | None = None
    ) -> EventFeed | None: ...

    def get_match_for_statistics(
        self, match_id: int, user: AuthenticatedUser | None = None
    ) -> MatchIdentity | None: ...

    def get_match_for_viewer(
        self, match_id: int, user: AuthenticatedUser | None = None
    ) -> MatchDetail | None: ...

    def get_organizer_match(self, match_id: int) -> MatchDetail | None: ...

    def matches_for_captain_date(
        self, match_date: date | None, captain_id: int, *, timezone_name: str | None = None
    ) -> list[MatchCard]: ...

    def matches_for_date(
        self,
        match_date: date | None,
        match_ids: set[int] | None = None,
        *,
        timezone_name: str | None = None,
    ) -> list[MatchCard]: ...

    def open_organizer_match_lineups(self, match_id: int) -> OrganizerMatchView: ...

    def organizer_matches(
        self,
        tournament_id: int,
        *,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        team_id: int | None = None,
        stage_id: int | None = None,
        round_id: int | None = None,
        group_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> MatchPage: ...

    def parse_timezone_name(self, name: str | None) -> ZoneInfo: ...

    def postpone_organizer_match(self, match_id: int) -> OrganizerMatchView: ...

    def public_matches(
        self,
        *,
        tournament_id: int | None = None,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        team_id: int | None = None,
        stage_id: int | None = None,
        round_id: int | None = None,
        group_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> MatchPage: ...

    def public_matches_for_local_date(
        self, match_date: date, timezone_name: str | None = None
    ) -> list[MatchCard]: ...

    def release_match_lease(
        self, match_id: int, judge_id: int, lease_token: UUID
    ) -> LeaseReleaseResult: ...

    def renew_match_lease(self, match_id: int, judge_id: int, lease_token: UUID) -> LeaseResult: ...

    def set_organizer_match_technical_result(
        self, match_id: int, home_score: int, away_score: int, result_type: str
    ) -> OrganizerMatchView: ...

    def takeover_match_lease(self, match_id: int, judge_id: int) -> LeaseResult: ...
