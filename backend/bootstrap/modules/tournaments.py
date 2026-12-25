from django.db import transaction

from apps.tournaments.application.public import TournamentsOperations
from apps.tournaments.application.use_cases.lifecycle import TournamentLifecycle
from apps.tournaments.infrastructure.db.lifecycle_repository import DjangoTournamentStateRepository
from apps.tournaments.infrastructure.operations import DjangoTournamentsOperations

tournament_lifecycle = TournamentLifecycle(DjangoTournamentStateRepository(), transaction.atomic)

tournaments_operations: TournamentsOperations = DjangoTournamentsOperations(tournament_lifecycle)
