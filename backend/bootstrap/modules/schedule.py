from apps.organizations.infrastructure.db.access_queries import organization_exists
from apps.schedule.application.public import ScheduleOperations
from apps.schedule.application.use_cases.venues import VenueUseCases
from apps.schedule.infrastructure.db.venue_repository import DjangoVenueRepository
from apps.schedule.infrastructure.operations import DjangoScheduleOperations

venue_use_cases = VenueUseCases(DjangoVenueRepository(), organization_exists)

schedule_operations: ScheduleOperations = DjangoScheduleOperations(venue_use_cases)
