from collections.abc import Callable
from typing import Protocol

from apps.common.errors import NotFoundError
from apps.schedule.domain.policies import venue_name
from apps.schedule.domain.venue import Venue


class VenueRepository(Protocol):
    def list(self, organization_id: int) -> list[Venue]: ...
    def create(self, organization_id: int, data: dict) -> Venue: ...
    def get(self, venue_id: int) -> Venue | None: ...
    def update(self, venue_id: int, changes: dict) -> Venue: ...
    def delete(self, venue_id: int) -> None: ...


class VenueUseCases:
    def __init__(self, repository: VenueRepository, organization_exists: Callable[[int], bool]):
        self.repository = repository
        self.organization_exists = organization_exists

    def _require_organization(self, organization_id: int) -> None:
        if not self.organization_exists(organization_id):
            raise NotFoundError("Organization not found")

    def list_organizer_venues(self, organization_id: int) -> list[Venue]:
        self._require_organization(organization_id)
        return self.repository.list(organization_id)

    def create_organizer_venue(self, organization_id: int, data: dict) -> Venue:
        self._require_organization(organization_id)
        return self.repository.create(organization_id, {**data, "name": venue_name(data["name"])})

    def get_organizer_venue(self, organization_id: int, venue_id: int) -> Venue:
        venue = self.repository.get(venue_id)
        if venue is None:
            raise NotFoundError("Venue not found")
        venue.require_organization(organization_id)
        return venue

    def update_organizer_venue(self, organization_id: int, venue_id: int, changes: dict) -> Venue:
        venue = self.get_organizer_venue(organization_id, venue_id)
        return self.repository.update(venue.id, venue.normalize_changes(changes))

    def delete_organizer_venue(self, organization_id: int, venue_id: int) -> None:
        self.repository.delete(self.get_organizer_venue(organization_id, venue_id).id)
