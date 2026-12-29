from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Protocol

from apps.common.errors import DomainValidationError, NotFoundError
from apps.matches.application.dto import OrganizerMatchView
from apps.matches.application.scheduling import MatchScheduleWriter
from apps.schedule.domain.planning import PlanningPolicy


class PlanningReader(Protocol):
    def tournament_organization(self, tournament_id: int) -> int | None: ...
    def stage_exists(self, tournament_id: int, stage_id: int) -> bool: ...
    def round_exists(self, stage_id: int, round_id: int) -> bool: ...
    def group_exists(self, stage_id: int, group_id: int) -> bool: ...
    def accepted_entries(self, tournament_id: int, ids: list[int]) -> set[int]: ...
    def venue_exists(self, organization_id: int, venue_id: int) -> bool: ...
    def active_officials(self, ids: list[int]) -> dict[int, str]: ...
    def referee_pool(self, organization_id: int, ids: list[int]) -> set[int]: ...
    def save_officials(self, match_id: int, officials: list[dict]) -> None: ...


class PlanningUseCases:
    def __init__(
        self,
        reader: PlanningReader,
        matches: MatchScheduleWriter,
        policy: PlanningPolicy,
        atomic: Callable[[], AbstractContextManager],
    ):
        self.reader = reader
        self.matches = matches
        self.policy = policy
        self.atomic = atomic

    def create(self, tournament_id: int, data: dict) -> OrganizerMatchView:
        reader = self.reader
        organization_id = reader.tournament_organization(tournament_id)
        if organization_id is None:
            raise NotFoundError("Tournament not found")
        stage_id = data["stage_id"]
        if not reader.stage_exists(tournament_id, stage_id):
            raise DomainValidationError("Stage must belong to the tournament")
        round_id, group_id = data.get("round_id"), data.get("group_id")
        if round_id is not None and not reader.round_exists(stage_id, round_id):
            raise DomainValidationError("Round must belong to the selected stage")
        if group_id is not None and not reader.group_exists(stage_id, group_id):
            raise DomainValidationError("Group must belong to the selected stage")
        home, away = data["home_entry_id"], data["away_entry_id"]
        self.policy.require_distinct_entries(home, away)
        self.policy.require_accepted_entries(
            home, away, reader.accepted_entries(tournament_id, [home, away])
        )
        venue_id = data.get("venue_id")
        self.policy.require_venue(
            venue_id is None or reader.venue_exists(organization_id, venue_id)
        )
        return self.matches.create(tournament_id, data)

    def reschedule(self, match_id: int, changes: dict) -> OrganizerMatchView:
        with self.atomic():
            match = self.matches.lock(match_id)
            self.policy.require_movable(match.status)
            if "venue_id" in changes:
                self.policy.require_venue(
                    changes["venue_id"] is None
                    or self.reader.venue_exists(match.organization_id, changes["venue_id"])
                )
            return self.matches.reschedule(match_id, changes)

    def replace_officials(self, match_id: int, officials: list[dict]) -> dict:
        with self.atomic():
            match = self.matches.lock(match_id)
            self.policy.require_official_changes(match.status)
            ids = [item["official_id"] for item in officials]
            self.policy.require_unique_officials(ids)
            users = self.reader.active_officials(ids)
            self.policy.require_active_officials(ids, set(users))
            self.policy.require_referee_pool(
                ids, self.reader.referee_pool(match.organization_id, ids)
            )
            self.reader.save_officials(match_id, officials)
            return {
                "match_id": match_id,
                "officials": [
                    {
                        "official_id": item["official_id"],
                        "name": users[item["official_id"]],
                        "role": item["role"],
                    }
                    for item in officials
                ],
            }
