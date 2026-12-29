"""Интерфейс операций модуля для HTTP и межмодульных потребителей."""

from typing import Any, Protocol

from apps.matches.application.dto import OrganizerMatchView
from apps.schedule.domain.venue import Venue


class ScheduleOperations(Protocol):
    def create_organizer_match(
        self, tournament_id: int, data: dict[str, Any]
    ) -> OrganizerMatchView: ...

    def create_organizer_venue(self, organization_id: int, data: dict[str, Any]) -> Venue: ...

    def delete_organizer_venue(self, organization_id: int, venue_id: int) -> None: ...

    def get_organizer_venue(self, organization_id: int, venue_id: int) -> Venue: ...

    def list_available_judges(self, organization_id: int) -> list[dict[str, Any]]: ...

    def list_organizer_venues(self, organization_id: int) -> list[Venue]: ...

    def replace_match_officials(self, match_id: int, officials: list[dict[str, Any]]) -> dict: ...

    def reschedule_organizer_match(
        self, match_id: int, changes: dict[str, Any]
    ) -> OrganizerMatchView: ...

    def update_organizer_venue(
        self, organization_id: int, venue_id: int, changes: dict[str, Any]
    ) -> OrganizerMatchView: ...
