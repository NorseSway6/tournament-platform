"""Готовые публичные интерфейсы приложения."""

from apps.matches.application.commands import MatchCommands
from apps.matches.infrastructure.db.queries.access import (
    can_view_match as can_view_match,
)
from apps.matches.infrastructure.db.queries.access import (
    is_match_official as is_match_official,
)
from apps.matches.infrastructure.db.queries.access import (
    match_by_id as match_by_id,
)
from apps.organizations.infrastructure.db.queries.access import (
    is_organization_organizer as is_organization_organizer,
)
from apps.organizations.infrastructure.db.queries.access import (
    organization_exists as organization_exists,
)
from apps.teams.infrastructure.db.queries.access import has_captain_team as has_captain_team
from apps.tournaments.infrastructure.db.queries.access import (
    group_by_id as group_by_id,
)
from apps.tournaments.infrastructure.db.queries.access import (
    has_tournament_access as has_tournament_access,
)
from apps.tournaments.infrastructure.db.queries.access import (
    is_tournament_organizer as is_tournament_organizer,
)
from apps.tournaments.infrastructure.db.queries.access import (
    round_by_id as round_by_id,
)
from apps.tournaments.infrastructure.db.queries.access import (
    stage_by_id as stage_by_id,
)
from apps.tournaments.infrastructure.db.queries.access import (
    tournament_by_id as tournament_by_id,
)
from bootstrap.modules.audit import correction_writer
from bootstrap.modules.devtools import build_seed_demo
from bootstrap.modules.identity_access import auth_use_cases as auth_use_cases
from bootstrap.modules.identity_access import profile_use_cases as profile_use_cases
from bootstrap.modules.matches import build_matches_operations
from bootstrap.modules.matches import match_access as match_access
from bootstrap.modules.organizations import organization_access as organization_access
from bootstrap.modules.organizations import organizations_operations as organizations_operations
from bootstrap.modules.registrations import registrations_operations as registrations_operations
from bootstrap.modules.schedule import schedule_operations as schedule_operations
from bootstrap.modules.search import search_use_case as search_use_case
from bootstrap.modules.standings_stats import match_statistics_use_case as match_statistics_use_case
from bootstrap.modules.standings_stats import (
    standings_stats_operations as standings_stats_operations,
)
from bootstrap.modules.teams import teams_operations as teams_operations
from bootstrap.modules.tournaments import tournament_access as tournament_access
from bootstrap.modules.tournaments import tournaments_operations as tournaments_operations

matches_operations = build_matches_operations(correction_writer)
match_commands = MatchCommands(matches_operations, match_access)
seed_demo = build_seed_demo(matches_operations)
