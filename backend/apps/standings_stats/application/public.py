"""Интерфейс операций модуля для HTTP и межмодульных потребителей."""

from typing import Any, Protocol


class StandingsStatsOperations(Protocol):
    def calculate_match_statistics(self, match: Any) -> dict: ...

    def calculate_tournament_standings(self, tournament: Any) -> dict[str, Any]: ...

    def tournament_scorers(self, tournament_id: int) -> list[dict]: ...
