from django.db import transaction

from apps.identity_access.infrastructure.db.selectors import user_id_by_identifier
from apps.organizations.application.access import OrganizationAccess
from apps.organizations.application.public import OrganizationsOperations
from apps.organizations.application.use_cases.organizations import OrganizationUseCases
from apps.organizations.infrastructure.db.queries.access import (
    organization_exists,
    organizer_membership,
)
from apps.organizations.infrastructure.db.repository.organizations import (
    DjangoOrganizationRepository,
)
from apps.organizations.infrastructure.operations import DjangoOrganizationsOperations

organization_use_cases = OrganizationUseCases(
    DjangoOrganizationRepository(),
    user_id_by_identifier,
    transaction.atomic,
)

organizations_operations: OrganizationsOperations = DjangoOrganizationsOperations(
    organization_use_cases
)

organization_access = OrganizationAccess(organization_exists, organizer_membership)
