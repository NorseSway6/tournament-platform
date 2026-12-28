from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.common.db_errors import django_validation_problems
from apps.common.errors import ConflictError, DomainValidationError
from apps.organizations.models import Organization
from apps.tournaments.infrastructure.db.projections.read import tournament_record
from apps.tournaments.infrastructure.db.repository.lifecycle import DjangoTournamentStateRepository
from apps.tournaments.models import Tournament


class DjangoTournamentRepository(DjangoTournamentStateRepository):
    def organization_exists(self, organization_id):
        return Organization.objects.filter(pk=organization_id).exists()

    @staticmethod
    def _save(row):
        try:
            row.full_clean()
            row.save()
        except ValidationError as error:
            raise DomainValidationError(
                "Tournament validation failed", problems=django_validation_problems(error)
            ) from error
        except IntegrityError as error:
            raise ConflictError(
                "Tournament slug already exists for this organization", code="slug_taken"
            ) from error
        return tournament_record(row)

    def create(self, organization_id, data):
        return self._save(Tournament(organization_id=organization_id, **data))

    def update(self, tournament_id, data):
        row = Tournament.objects.get(pk=tournament_id)
        for field, value in data.items():
            setattr(row, field, value)
        return self._save(row)

    def exists(self, tournament_id):
        return Tournament.objects.filter(pk=tournament_id).exists()

    def has_entries_or_matches(self, tournament_id):
        return (
            Tournament.objects.filter(pk=tournament_id, entries__isnull=False).exists()
            or Tournament.objects.filter(pk=tournament_id, matches__isnull=False).exists()
        )

    def delete(self, tournament_id):
        Tournament.objects.get(pk=tournament_id).delete()
