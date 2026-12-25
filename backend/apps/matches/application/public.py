"""Интерфейс операций модуля для HTTP и межмодульных потребителей."""

from datetime import date
from typing import Any, Protocol
from uuid import UUID
from zoneinfo import ZoneInfo


class MatchesOperations(Protocol):
    def acquire_match_lease(self, match_id: int, judge_id: int) -> dict[str, Any]: ...

    def append_match_event(
        self, match_id: int, judge_id: int, event_data: dict[str, Any]
    ) -> tuple[dict[str, Any], bool]: ...

    def append_match_events(
        self, match_id: int, judge_id: int, events_data: list[dict[str, Any]], lease_token: UUID
    ) -> tuple[dict[str, Any], bool]: ...

    def assigned_match_ids(self, user_id: int) -> set[int]: ...

    def cancel_organizer_match(self, match_id: int) -> Any: ...

    def close_organizer_live_match(
        self, match_id: int, home_score: int, away_score: int
    ) -> Any: ...

    def confirm_match(self, match_id: int, judge_id: int, lease_token: UUID) -> Any: ...

    def correct_organizer_match_event(
        self,
        match_id: int,
        actor_user_id: int,
        event_id: Any,
        action: str,
        replacement: dict[str, Any] | None,
        reason: str,
    ) -> dict: ...

    def get_match_event_feed(
        self, match_id: int, after_seq: int, user: Any = None
    ) -> dict | None: ...

    def get_match_for_statistics(self, match_id: int, user: Any = None) -> Any | None: ...

    def get_match_for_viewer(self, match_id: int, user: Any = None) -> Any | None: ...

    def get_organizer_match(self, match_id: int) -> Any | None: ...

    def matches_for_captain_date(
        self, match_date: date | None, captain_id: int, *, timezone_name: str | None = None
    ) -> list[Any]: ...

    def matches_for_date(
        self,
        match_date: date | None,
        match_ids: set[int] | None = None,
        *,
        timezone_name: str | None = None,
    ) -> list[Any]: ...

    def open_organizer_match_lineups(self, match_id: int) -> Any: ...

    def organizer_matches(
        self,
        tournament_id: int,
        *,
        status: str | None = None,
        team_id: int | None = None,
        stage_id: int | None = None,
        round_id: int | None = None,
        group_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> Any: ...

    def parse_timezone_name(self, name: str | None) -> ZoneInfo: ...

    def postpone_organizer_match(self, match_id: int) -> Any: ...

    def public_matches(
        self,
        *,
        tournament_id: int | None = None,
        status: str | None = None,
        team_id: int | None = None,
        stage_id: int | None = None,
        round_id: int | None = None,
        group_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> Any: ...

    def public_matches_for_local_date(
        self, match_date: date, timezone_name: str | None = None
    ) -> Any: ...

    def release_match_lease(
        self, match_id: int, judge_id: int, lease_token: UUID
    ) -> dict[str, Any]: ...

    def renew_match_lease(
        self, match_id: int, judge_id: int, lease_token: UUID
    ) -> dict[str, Any]: ...

    def set_organizer_match_technical_result(
        self, match_id: int, home_score: int, away_score: int, result_type: str
    ) -> Any: ...

    def takeover_match_lease(self, match_id: int, judge_id: int) -> dict[str, Any]: ...
