from collections.abc import Callable
from typing import Protocol

from apps.common.errors import DomainValidationError, ForbiddenError, NotFoundError
from apps.schedule.domain.policies import venue_name


class VenueState(Protocol):
    id: int
    organization_id: int


class VenueRepository(Protocol):
    def list(self, organization_id: int) -> list[VenueState]: ...
    def create(self, organization_id: int, data: dict) -> VenueState: ...
    def get(self, venue_id: int) -> VenueState | None: ...
    def update(self, venue: VenueState, changes: dict) -> None: ...
    def delete(self, venue: VenueState) -> None: ...


class VenueUseCases:
    def __init__(self, repository: VenueRepository, organization_exists: Callable[[int], bool]):
        self.repository = repository
        self.organization_exists = organization_exists

    def _require_organization(self, organization_id: int) -> None:
        if not self.organization_exists(organization_id):
            raise NotFoundError("Organization not found")

    def list_organizer_venues(self, organization_id: int) -> list[VenueState]:
        self._require_organization(organization_id)
        return self.repository.list(organization_id)

    def create_organizer_venue(self, organization_id: int, data: dict) -> VenueState:
        self._require_organization(organization_id)
        return self.repository.create(organization_id, {**data, "name": venue_name(data["name"])})

    def get_organizer_venue(self, organization_id: int, venue_id: int) -> VenueState:
        venue = self.repository.get(venue_id)
        if venue is None:
            raise NotFoundError("Venue not found")
        if venue.organization_id != organization_id:
            raise ForbiddenError("Venue is outside the organizer scope")
        return venue

    def update_organizer_venue(
        self, organization_id: int, venue_id: int, changes: dict
    ) -> VenueState:
        venue = self.get_organizer_venue(organization_id, venue_id)
        if not changes:
            raise DomainValidationError("At least one field must be provided")
        if "name" in changes:
            changes["name"] = venue_name(changes["name"])
        self.repository.update(venue, changes)
        return venue

    def delete_organizer_venue(self, organization_id: int, venue_id: int) -> None:
        self.repository.delete(self.get_organizer_venue(organization_id, venue_id))
