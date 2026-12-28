from django.db import transaction
from django.utils import timezone

from apps.media_assets.infrastructure.adapters.images import normalize_avatar
from apps.registrations.application.public import RegistrationsOperations
from apps.registrations.application.use_cases.decisions import RegistrationDecisions
from apps.registrations.application.use_cases.entries import EntryUseCases
from apps.registrations.application.use_cases.lineups import LineupUseCases
from apps.registrations.domain.entities import RegistrationRosterPolicy
from apps.registrations.infrastructure.db.repository.decisions import DjangoDecisionRepository
from apps.registrations.infrastructure.db.repository.entries import DjangoEntryRepository
from apps.registrations.infrastructure.db.repository.lineups import DjangoLineupRepository
from apps.registrations.infrastructure.operations import DjangoRegistrationsOperations
from apps.teams.application.photos import CaptainPlayerPhotos
from apps.teams.infrastructure.db.repository.photos import captain_photo_target
from apps.teams.infrastructure.db.repository.players import DjangoPlayerRegistry

registration_decisions = RegistrationDecisions(DjangoDecisionRepository(), transaction.atomic)

registrations_operations: RegistrationsOperations = DjangoRegistrationsOperations(
    registration_decisions,
    LineupUseCases(DjangoLineupRepository(), transaction.atomic),
    EntryUseCases(
        DjangoEntryRepository(),
        DjangoPlayerRegistry(),
        RegistrationRosterPolicy(),
        transaction.atomic,
        timezone.now,
    ),
    CaptainPlayerPhotos(captain_photo_target, normalize_avatar),
)
