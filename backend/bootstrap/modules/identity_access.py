"""Сборка зависимостей модуля identity_access."""

from django.db import transaction
from django.utils import timezone

from apps.identity_access.application.public import AuthUseCases, ProfileUseCases
from apps.identity_access.application.use_cases.photos import ProfilePhotoUseCase
from apps.identity_access.infrastructure.adapters.profile import DjangoProfileAdapter, avatar_target
from apps.identity_access.infrastructure.adapters.role_context import ModuleRoleContextReader
from apps.identity_access.infrastructure.adapters.tokens import DjangoTokenCodec
from apps.identity_access.infrastructure.db.repository.auth import DjangoAuthRepository
from apps.matches.infrastructure.db.queries.roles import judge_matches
from apps.media_assets.infrastructure.adapters.images import normalize_avatar
from apps.teams.infrastructure.db.queries.roles import captain_teams
from apps.teams.infrastructure.db.repository.photos import linked_player_photo
from apps.tournaments.infrastructure.db.queries.roles import organizer_organizations

auth_use_cases = AuthUseCases(
    DjangoAuthRepository(), DjangoTokenCodec(), transaction.atomic, timezone.now
)
profile_adapter = DjangoProfileAdapter()
profile_use_cases = ProfileUseCases(
    profile_adapter,
    ModuleRoleContextReader(captain_teams, organizer_organizations, judge_matches),
    ProfilePhotoUseCase(linked_player_photo, avatar_target, normalize_avatar),
)
