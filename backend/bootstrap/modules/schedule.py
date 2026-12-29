from django.db import transaction

from apps.matches.infrastructure.db.repository.schedule import DjangoMatchScheduleWriter
from apps.organizations.infrastructure.db.queries.access import organization_exists
from apps.schedule.application.public import ScheduleOperations
from apps.schedule.application.use_cases.planning import PlanningUseCases
from apps.schedule.application.use_cases.venues import VenueUseCases
from apps.schedule.domain.planning import MatchPlanningPolicy
from apps.schedule.infrastructure.db.repository.planning import DjangoPlanningReader
from apps.schedule.infrastructure.db.repository.venues import DjangoVenueRepository
from apps.schedule.infrastructure.operations import DjangoScheduleOperations

venue_use_cases = VenueUseCases(DjangoVenueRepository(), organization_exists)

schedule_operations: ScheduleOperations = DjangoScheduleOperations(
    venue_use_cases,
    PlanningUseCases(
        DjangoPlanningReader(),
        DjangoMatchScheduleWriter(),
        MatchPlanningPolicy(),
        transaction.atomic,
    ),
)
