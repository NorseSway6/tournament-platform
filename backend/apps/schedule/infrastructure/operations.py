"""Django-реализация публичных операций модуля."""

from apps.schedule.application.use_cases.planning import PlanningUseCases
from apps.schedule.application.use_cases.venues import VenueUseCases
from apps.schedule.infrastructure.db.repository.planning import list_available_judges


class DjangoScheduleOperations:
    def __init__(self, venues: VenueUseCases, planning: PlanningUseCases):
        self.create_organizer_match = planning.create
        self.replace_match_officials = planning.replace_officials
        self.reschedule_organizer_match = planning.reschedule
        self.create_organizer_venue = venues.create_organizer_venue
        self.delete_organizer_venue = venues.delete_organizer_venue
        self.get_organizer_venue = venues.get_organizer_venue
        self.list_organizer_venues = venues.list_organizer_venues
        self.update_organizer_venue = venues.update_organizer_venue

    list_available_judges = staticmethod(list_available_judges)
