from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Protocol

from apps.common.errors import ConflictError, DomainValidationError, NotFoundError
from apps.organizations.domain.policies import validate_changes


class OrganizationState(Protocol):
    id: int


class MembershipState(Protocol):
    id: int
    role: str


class OrganizationRepository(Protocol):
    def create(self, data: dict) -> OrganizationState: ...
    def lock(self, organization_id: int) -> OrganizationState | None: ...
    def update(self, organization: OrganizationState, changes: dict) -> None: ...
    def delete(self, organization: OrganizationState) -> None: ...
    def add_member(
        self, organization_id: int, user_id: int, role: str
    ) -> tuple[MembershipState, bool]: ...
    def member(self, organization_id: int, member_id: int) -> MembershipState | None: ...
    def has_other_organizer(self, organization_id: int, member_id: int) -> bool: ...
    def remove_member(self, membership: MembershipState) -> None: ...


class OrganizationUseCases:
    def __init__(
        self,
        repository: OrganizationRepository,
        user_id_by_identifier: Callable[[str], int | None],
        atomic: Callable[[], AbstractContextManager],
    ):
        self.repository = repository
        self.user_id_by_identifier = user_id_by_identifier
        self.atomic = atomic

    def _locked(self, organization_id: int) -> OrganizationState:
        organization = self.repository.lock(organization_id)
        if organization is None:
            raise NotFoundError("Organization not found")
        return organization

    def create_organization(self, data: dict, creator_id: int) -> OrganizationState:
        with self.atomic():
            organization = self.repository.create(data)
            self.repository.add_member(organization.id, creator_id, "organizer")
            return organization

    def update_organization(self, organization_id: int, changes: dict) -> OrganizationState:
        changes = validate_changes(changes)
        with self.atomic():
            organization = self._locked(organization_id)
            self.repository.update(organization, changes)
            return organization

    def delete_organization(self, organization_id: int) -> None:
        with self.atomic():
            self.repository.delete(self._locked(organization_id))

    def add_organization_member(
        self, organization_id: int, identifier: str, role: str
    ) -> tuple[MembershipState, bool]:
        if role not in ("organizer", "referee"):
            raise DomainValidationError("Unsupported organization member role")
        user_id = self.user_id_by_identifier(identifier)
        if user_id is None:
            raise NotFoundError("Active user not found")
        with self.atomic():
            self._locked(organization_id)
            return self.repository.add_member(organization_id, user_id, role)

    def remove_organization_member(self, organization_id: int, member_id: int) -> None:
        with self.atomic():
            self._locked(organization_id)
            member = self.repository.member(organization_id, member_id)
            if member is None:
                raise NotFoundError("Organization member not found")
            if member.role == "organizer" and not self.repository.has_other_organizer(
                organization_id, member.id
            ):
                raise ConflictError("Cannot remove the last organizer", code="last_organizer")
            self.repository.remove_member(member)
