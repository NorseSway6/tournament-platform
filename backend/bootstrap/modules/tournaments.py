from django.db import transaction

from apps.tournaments.application.access import TournamentAccess
from apps.tournaments.application.public import TournamentsOperations
from apps.tournaments.application.use_cases.group_assignments import GroupAssignmentUseCases
from apps.tournaments.application.use_cases.lifecycle import TournamentLifecycle
from apps.tournaments.application.use_cases.management import TournamentManagement
from apps.tournaments.domain.entities import GroupAssignments
from apps.tournaments.infrastructure.db.queries.access import (
    group_stage_id,
    round_stage_id,
    stage_tournament_id,
    tournament_scope,
)
from apps.tournaments.infrastructure.db.repository.groups import DjangoGroupAssignmentRepository
from apps.tournaments.infrastructure.db.repository.lifecycle import DjangoTournamentStateRepository
from apps.tournaments.infrastructure.db.repository.tournaments import DjangoTournamentRepository
from apps.tournaments.infrastructure.operations import DjangoTournamentsOperations

tournament_lifecycle = TournamentLifecycle(DjangoTournamentStateRepository(), transaction.atomic)

tournaments_operations: TournamentsOperations = DjangoTournamentsOperations(
    tournament_lifecycle,
    GroupAssignmentUseCases(
        DjangoGroupAssignmentRepository(), GroupAssignments(), transaction.atomic
    ),
    TournamentManagement(DjangoTournamentRepository(), transaction.atomic),
)

tournament_access = TournamentAccess(
    tournament_scope, stage_tournament_id, group_stage_id, round_stage_id
)
