from typing import Protocol

from apps.standings_stats.domain.match_statistics import calculate_statistics
from apps.standings_stats.domain.snapshots import EventSnapshot, MatchSnapshot


class MatchStatisticsReader(Protocol):
    def __call__(self, match_id: int) -> tuple[MatchSnapshot, list[EventSnapshot]]: ...


class MatchStatisticsUseCase:
    def __init__(self, reader: MatchStatisticsReader):
        self.reader = reader

    def calculate(self, match_id: int) -> dict:
        match, events = self.reader(match_id)
        return calculate_statistics(match, events)
