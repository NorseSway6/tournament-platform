from django.db import IntegrityError

from apps.common.errors import ConflictError
from apps.schedule.domain.venue import Venue as VenueEntity
from apps.schedule.models import Venue


def _entity(row):
    return VenueEntity(row.id, row.organization_id, row.name, row.address, row.notes)


class DjangoVenueRepository:
    def list(self, organization_id):
        return [
            _entity(row)
            for row in Venue.objects.filter(organization_id=organization_id).order_by("name", "id")
        ]

    def get(self, venue_id):
        row = Venue.objects.filter(pk=venue_id).first()
        return _entity(row) if row else None

    def create(self, organization_id, data):
        try:
            return _entity(Venue.objects.create(organization_id=organization_id, **data))
        except IntegrityError as error:
            raise ConflictError("Venue name already exists", code="venue_name_taken") from error

    def update(self, venue_id, changes):
        venue = Venue.objects.get(pk=venue_id)
        for field, value in changes.items():
            setattr(venue, field, value)
        try:
            venue.save(update_fields=list(changes))
            return _entity(venue)
        except IntegrityError as error:
            raise ConflictError("Venue name already exists", code="venue_name_taken") from error

    def delete(self, venue_id):
        Venue.objects.get(pk=venue_id).delete()
