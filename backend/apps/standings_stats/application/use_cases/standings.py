from collections.abc import Callable

from apps.standings_stats.domain.scorers import ScorerCalculator
from apps.standings_stats.domain.standings import (
    StageMatch,
    StandingEntry,
    StandingsCalculator,
    StandingStage,
)


class ScorerUseCase:
    def __init__(self, read_rows: Callable[[int], list[dict]], calculator: ScorerCalculator):
        self.read_rows = read_rows
        self.calculator = calculator

    def calculate(self, tournament_id: int) -> list[dict]:
        return self.calculator(self.read_rows(tournament_id))


class StandingsUseCase:
    def __init__(
        self,
        entries: Callable[[int], list[StandingEntry]],
        matches: Callable[[int], list[StageMatch]],
        stages: Callable[[int], list[StandingStage]],
        fixture_entries: Callable[[int], dict[int, set[int]]],
        assigned_entries: Callable[[int], dict[int, set[int]]],
        calculator: StandingsCalculator,
    ):
        self.entries = entries
        self.matches = matches
        self.stages = stages
        self.fixture_entries = fixture_entries
        self.assigned_entries = assigned_entries
        self.calculator = calculator

    def calculate(self, tournament_id: int, regulation: dict) -> dict:
        return self.calculator(
            tournament_id,
            regulation,
            self.entries(tournament_id),
            self.matches(tournament_id),
            self.stages(tournament_id),
            self.fixture_entries(tournament_id),
            self.assigned_entries(tournament_id),
        )
