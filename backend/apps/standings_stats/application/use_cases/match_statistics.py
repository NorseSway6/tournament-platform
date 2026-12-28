from typing import Protocol

from apps.standings_stats.domain.match_statistics import MatchStatisticsCalculator
from apps.standings_stats.domain.snapshots import EventSnapshot, MatchSnapshot


class MatchStatisticsReader(Protocol):
    def __call__(self, match_id: int) -> tuple[MatchSnapshot, list[EventSnapshot]]: ...


class MatchStatisticsUseCase:
    def __init__(self, reader: MatchStatisticsReader, calculator: MatchStatisticsCalculator):
        self.reader = reader
        self.calculator = calculator

    def calculate(self, match_id: int) -> dict:
        match, events = self.reader(match_id)
        return self.calculator(match, events)
