from django.db import IntegrityError

from apps.common.errors import ConflictError
from apps.schedule.models import Venue


class DjangoVenueRepository:
    def list(self, organization_id):
        return list(Venue.objects.filter(organization_id=organization_id).order_by("name", "id"))

    def get(self, venue_id):
        return Venue.objects.filter(pk=venue_id).first()

    def create(self, organization_id, data):
        try:
            return Venue.objects.create(organization_id=organization_id, **data)
        except IntegrityError as error:
            raise ConflictError("Venue name already exists", code="venue_name_taken") from error

    def update(self, venue, changes):
        for field, value in changes.items():
            setattr(venue, field, value)
        try:
            venue.save(update_fields=list(changes))
        except IntegrityError as error:
            raise ConflictError("Venue name already exists", code="venue_name_taken") from error

    def delete(self, venue):
        venue.delete()
