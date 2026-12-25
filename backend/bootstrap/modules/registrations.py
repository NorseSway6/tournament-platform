from django.db import transaction

from apps.registrations.application.public import RegistrationsOperations
from apps.registrations.application.use_cases.decisions import RegistrationDecisions
from apps.registrations.infrastructure.db.decision_repository import DjangoDecisionRepository
from apps.registrations.infrastructure.operations import DjangoRegistrationsOperations

registration_decisions = RegistrationDecisions(DjangoDecisionRepository(), transaction.atomic)

registrations_operations: RegistrationsOperations = DjangoRegistrationsOperations(
    registration_decisions
)
