from collections.abc import Callable

from apps.standings_stats.domain.scorers import aggregate_scorers
from apps.standings_stats.domain.standings import (
    StageMatch,
    StandingEntry,
    StandingStage,
    _rules_for,
    _standings_for_stage,
)


class ScorerUseCase:
    def __init__(self, read_rows: Callable[[int], list[dict]]):
        self.read_rows = read_rows

    def calculate(self, tournament_id: int) -> list[dict]:
        return aggregate_scorers(self.read_rows(tournament_id))


class StandingsUseCase:
    def __init__(
        self,
        entries: Callable[[int], list[StandingEntry]],
        matches: Callable[[int], list[StageMatch]],
        stages: Callable[[int], list[StandingStage]],
        fixture_entries: Callable[[int], dict[int, set[int]]],
        assigned_entries: Callable[[int], dict[int, set[int]]],
    ):
        self.entries = entries
        self.matches = matches
        self.stages = stages
        self.fixture_entries = fixture_entries
        self.assigned_entries = assigned_entries

    def calculate(self, tournament_id: int, regulation: dict) -> dict:
        entries = self.entries(tournament_id)
        matches_by_stage: dict[int, list[StageMatch]] = {}
        for match in self.matches(tournament_id):
            matches_by_stage.setdefault(match.stage_id, []).append(match)
        fixture_ids = self.fixture_entries(tournament_id)
        assigned_ids = self.assigned_entries(tournament_id)
        rules = _rules_for(regulation)
        stages = []
        for stage in self.stages(tournament_id):
            if stage.kind not in ("league", "groups"):
                continue
            matches = matches_by_stage.get(stage.id, [])
            groups = []
            if stage.kind == "groups":
                for group in stage.groups:
                    group_matches = [match for match in matches if match.group_id == group.id]
                    entry_ids = assigned_ids.get(group.id, fixture_ids.get(group.id, set()))
                    group_entries = [entry for entry in entries if entry.id in entry_ids]
                    groups.append(
                        {
                            "group_id": group.id,
                            "group_name": group.name,
                            "items": _standings_for_stage(group_entries, group_matches, rules),
                        }
                    )
                items = []
            else:
                items = _standings_for_stage(entries, matches, rules)
            stages.append(
                {
                    "stage_id": stage.id,
                    "stage_name": stage.name,
                    "stage_kind": stage.kind,
                    "items": items,
                    "groups": groups,
                }
            )
        return {"tournament_id": tournament_id, "stages": stages, "rules": rules}
