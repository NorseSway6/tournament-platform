from dataclasses import dataclass
from enum import StrEnum

from apps.common.errors import ConflictError, DomainValidationError


class OrganizationRole(StrEnum):
    ORGANIZER = "organizer"
    REFEREE = "referee"


@dataclass(frozen=True)
class OrganizationMember:
    id: int
    role: str

    def require_removable(self, has_other_organizer: bool) -> None:
        if self.role == OrganizationRole.ORGANIZER and not has_other_organizer:
            raise ConflictError("Cannot remove the last organizer", code="last_organizer")


def require_member_role(role: str) -> None:
    if role not in tuple(OrganizationRole):
        raise DomainValidationError("Unsupported organization member role")
