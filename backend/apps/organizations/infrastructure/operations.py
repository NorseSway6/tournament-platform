"""Django-реализация публичных операций модуля."""

from apps.organizations.application.use_cases.organizations import OrganizationUseCases
from apps.organizations.infrastructure.db.queries.organizations import (
    get_organization_by_slug,
    list_organization_members,
    list_organizations,
)
from apps.organizations.infrastructure.db.read_projection import member_record, organization_record


class DjangoOrganizationsOperations:
    def __init__(self, use_cases: OrganizationUseCases):
        self.create_organization = use_cases.create_organization
        self.update_organization = use_cases.update_organization
        self.delete_organization = use_cases.delete_organization
        self.add_organization_member = use_cases.add_organization_member
        self.remove_organization_member = use_cases.remove_organization_member

    @staticmethod
    def get_organization_by_slug(slug):
        row = get_organization_by_slug(slug)
        return organization_record(row) if row else None

    @staticmethod
    def list_organization_members(organization_id):
        return [member_record(row) for row in list_organization_members(organization_id)]

    @staticmethod
    def list_organizations(user_id):
        return [organization_record(row) for row in list_organizations(user_id)]
