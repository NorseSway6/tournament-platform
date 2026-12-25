from apps.matches.infrastructure.db.statistics_projection import (
    fixture_group_entries,
    load_match_statistics,
    scorer_goal_rows,
    standing_matches,
)
from apps.registrations.infrastructure.db.selectors import standing_entries
from apps.standings_stats.application.public import StandingsStatsOperations
from apps.standings_stats.application.use_cases.match_statistics import MatchStatisticsUseCase
from apps.standings_stats.application.use_cases.standings import ScorerUseCase, StandingsUseCase
from apps.standings_stats.infrastructure.operations import DjangoStandingsStatsOperations
from apps.tournaments.infrastructure.db.standing_projection import (
    assigned_group_entries,
    standing_stages,
)

scorer_use_case = ScorerUseCase(scorer_goal_rows)
standings_use_case = StandingsUseCase(
    standing_entries,
    standing_matches,
    standing_stages,
    fixture_group_entries,
    assigned_group_entries,
)


match_statistics_use_case = MatchStatisticsUseCase(load_match_statistics)

standings_stats_operations: StandingsStatsOperations = DjangoStandingsStatsOperations(
    match_statistics_use_case, standings_use_case, scorer_use_case
)
