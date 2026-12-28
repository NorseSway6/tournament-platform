from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Protocol

from apps.common.errors import NotFoundError
from apps.organizations.application.dto import MemberRecord, OrganizationRecord
from apps.organizations.domain.entities import OrganizationMember, require_member_role
from apps.organizations.domain.policies import validate_changes


class OrganizationRepository(Protocol):
    def create(self, data: dict) -> OrganizationRecord: ...
    def lock(self, organization_id: int) -> OrganizationRecord | None: ...
    def update(self, organization_id: int, changes: dict) -> OrganizationRecord: ...
    def delete(self, organization_id: int) -> None: ...
    def add_member(
        self, organization_id: int, user_id: int, role: str
    ) -> tuple[MemberRecord, bool]: ...
    def member(self, organization_id: int, member_id: int) -> MemberRecord | None: ...
    def has_other_organizer(self, organization_id: int, member_id: int) -> bool: ...
    def remove_member(self, membership_id: int) -> None: ...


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

    def _locked(self, organization_id: int) -> OrganizationRecord:
        organization = self.repository.lock(organization_id)
        if organization is None:
            raise NotFoundError("Organization not found")
        return organization

    def create_organization(self, data: dict, creator_id: int) -> OrganizationRecord:
        with self.atomic():
            organization = self.repository.create(data)
            self.repository.add_member(organization.id, creator_id, "organizer")
            return organization

    def update_organization(self, organization_id: int, changes: dict) -> OrganizationRecord:
        changes = validate_changes(changes)
        with self.atomic():
            organization = self._locked(organization_id)
            return self.repository.update(organization.id, changes)

    def delete_organization(self, organization_id: int) -> None:
        with self.atomic():
            self.repository.delete(self._locked(organization_id).id)

    def add_organization_member(
        self, organization_id: int, identifier: str, role: str
    ) -> tuple[MemberRecord, bool]:
        require_member_role(role)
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
            state = OrganizationMember(member.id, member.role)
            state.require_removable(
                member.role != "organizer"
                or self.repository.has_other_organizer(organization_id, member.id)
            )
            self.repository.remove_member(member.id)
