"""Сборка зависимостей модуля identity_access."""

from django.db import transaction
from django.utils import timezone

from apps.identity_access.application.public import AuthUseCases, ProfileUseCases
from apps.identity_access.infrastructure.adapters.profile import DjangoProfileAdapter
from apps.identity_access.infrastructure.adapters.role_context import ModuleRoleContextReader
from apps.identity_access.infrastructure.adapters.tokens import DjangoTokenCodec
from apps.identity_access.infrastructure.db.repositories import DjangoAuthRepository
from apps.matches.infrastructure.db.role_context import judge_matches
from apps.teams.infrastructure.db.role_context import captain_teams
from apps.tournaments.infrastructure.db.role_context import organizer_organizations

auth_use_cases = AuthUseCases(
    DjangoAuthRepository(), DjangoTokenCodec(), transaction.atomic, timezone.now
)
profile_adapter = DjangoProfileAdapter()
profile_use_cases = ProfileUseCases(
    profile_adapter,
    ModuleRoleContextReader(captain_teams, organizer_organizations, judge_matches),
    profile_adapter,
)
