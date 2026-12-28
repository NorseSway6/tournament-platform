from django.db import transaction

from apps.identity_access.infrastructure.db.selectors import user_exists, user_id_by_identifier
from apps.teams.application.public import TeamsOperations
from apps.teams.application.use_cases.captain import TeamUseCases
from apps.teams.infrastructure.db.repository.teams import DjangoTeamRepository
from apps.teams.infrastructure.operations import DjangoTeamsOperations

team_use_cases = TeamUseCases(
    DjangoTeamRepository(), user_exists, user_id_by_identifier, transaction.atomic
)

teams_operations: TeamsOperations = DjangoTeamsOperations(team_use_cases)
