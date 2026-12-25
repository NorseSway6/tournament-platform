"""Django-реализация публичных операций модуля."""

from apps.organizations.application.use_cases.organizations import OrganizationUseCases
from apps.organizations.infrastructure.db.selectors import (
    get_organization_by_slug,
    list_organization_members,
    list_organizations,
)


class DjangoOrganizationsOperations:
    def __init__(self, use_cases: OrganizationUseCases):
        self.create_organization = use_cases.create_organization
        self.update_organization = use_cases.update_organization
        self.delete_organization = use_cases.delete_organization
        self.add_organization_member = use_cases.add_organization_member
        self.remove_organization_member = use_cases.remove_organization_member

    get_organization_by_slug = staticmethod(get_organization_by_slug)
    list_organization_members = staticmethod(list_organization_members)
    list_organizations = staticmethod(list_organizations)
