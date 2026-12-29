from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models.deletion import ProtectedError

from apps.common.db_errors import django_validation_problems
from apps.common.errors import ConflictError, DomainValidationError
from apps.organizations.infrastructure.db.read_projection import member_record, organization_record
from apps.organizations.models import Organization, OrganizationMember


class DjangoOrganizationRepository:
    def _save(self, organization):
        try:
            organization.full_clean(validate_unique=False, validate_constraints=False)
            organization.save()
        except ValidationError as error:
            raise DomainValidationError(
                "Organization validation failed", problems=django_validation_problems(error)
            ) from error
        except IntegrityError as error:
            raise ConflictError("Organization slug already exists", code="slug_taken") from error

    def create(self, data):
        organization = Organization(**data)
        self._save(organization)
        return organization_record(organization)

    def lock(self, organization_id):
        row = Organization.objects.select_for_update().filter(pk=organization_id).first()
        return organization_record(row) if row else None

    def update(self, organization_id, changes):
        organization = Organization.objects.get(pk=organization_id)
        for field, value in changes.items():
            setattr(organization, field, value)
        self._save(organization)
        return organization_record(organization)

    def delete(self, organization_id):
        organization = Organization.objects.get(pk=organization_id)
        try:
            organization.delete()
        except ProtectedError as error:
            raise ConflictError(
                "Organization is referenced by tournaments, venues, or audit records",
                code="organization_in_use",
            ) from error

    def add_member(self, organization_id, user_id, role):
        member, created = OrganizationMember.objects.get_or_create(
            organization_id=organization_id, user_id=user_id, role=role
        )
        return member_record(member), created

    def member(self, organization_id, member_id):
        row = (
            OrganizationMember.objects.select_related("user")
            .filter(organization_id=organization_id, pk=member_id)
            .first()
        )
        return member_record(row) if row else None

    def has_other_organizer(self, organization_id, member_id):
        return (
            OrganizationMember.objects.filter(organization_id=organization_id, role="organizer")
            .exclude(pk=member_id)
            .exists()
        )

    def remove_member(self, membership_id):
        OrganizationMember.objects.filter(pk=membership_id).delete()
