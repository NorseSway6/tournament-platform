from dataclasses import dataclass

from apps.common.errors import DomainValidationError, ForbiddenError
from apps.schedule.domain.policies import venue_name


@dataclass(frozen=True)
class Venue:
    id: int
    organization_id: int
    name: str
    address: str
    notes: str

    def require_organization(self, organization_id: int) -> None:
        if self.organization_id != organization_id:
            raise ForbiddenError("Venue is outside the organizer scope")

    def normalize_changes(self, changes: dict) -> dict:
        if not changes:
            raise DomainValidationError("At least one field must be provided")
        changes = dict(changes)
        if "name" in changes:
            changes["name"] = venue_name(changes["name"])
        return changes
