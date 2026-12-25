"""Django-реализация публичных операций модуля."""

from apps.schedule.application.use_cases.venues import VenueUseCases
from apps.schedule.infrastructure.db.workflows.planning import (
    create_organizer_match,
    list_available_judges,
    replace_match_officials,
    reschedule_organizer_match,
)


class DjangoScheduleOperations:
    def __init__(self, venues: VenueUseCases):
        self.create_organizer_venue = venues.create_organizer_venue
        self.delete_organizer_venue = venues.delete_organizer_venue
        self.get_organizer_venue = venues.get_organizer_venue
        self.list_organizer_venues = venues.list_organizer_venues
        self.update_organizer_venue = venues.update_organizer_venue

    create_organizer_match = staticmethod(create_organizer_match)
    list_available_judges = staticmethod(list_available_judges)
    replace_match_officials = staticmethod(replace_match_officials)
    reschedule_organizer_match = staticmethod(reschedule_organizer_match)
