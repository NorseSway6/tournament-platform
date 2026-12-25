from apps.standings_stats.application.use_cases.match_statistics import MatchStatisticsUseCase
from apps.standings_stats.application.use_cases.standings import ScorerUseCase, StandingsUseCase


class DjangoStandingsStatsOperations:
    def __init__(
        self, matches: MatchStatisticsUseCase, standings: StandingsUseCase, scorers: ScorerUseCase
    ):
        self.matches = matches
        self.standings = standings
        self.tournament_scorers = scorers.calculate

    def calculate_match_statistics(self, match) -> dict:
        return self.matches.calculate(match.id)

    def calculate_tournament_standings(self, tournament) -> dict:
        return self.standings.calculate(tournament.id, tournament.regulation)
