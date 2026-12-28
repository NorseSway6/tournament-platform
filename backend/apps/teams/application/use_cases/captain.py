from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Protocol

from apps.common.errors import (
    NotFoundError,
    ServiceUnavailableError,
)
from apps.teams.application.dto import TeamRecord
from apps.teams.domain.entities import Team
from apps.teams.domain.policies import normalize_team_name


class TeamRepository(Protocol):
    def create(self, captain_id: int, name: str, city: str) -> TeamRecord: ...
    def by_id(self, team_id: int, *, lock: bool = False) -> TeamRecord | None: ...
    def transfer(self, team_id: int, captain_id: int) -> TeamRecord: ...
    def update(self, team_id: int, changes: dict) -> TeamRecord: ...


class TeamUseCases:
    def __init__(
        self,
        repository: TeamRepository,
        user_exists: Callable[[int], bool],
        active_user_id: Callable[[str], int | None],
        atomic: Callable[[], AbstractContextManager],
    ):
        self.repository = repository
        self.user_exists = user_exists
        self.active_user_id = active_user_id
        self.atomic = atomic

    def create_captain_team(self, captain_id: int, data: dict) -> TeamRecord:
        if not self.user_exists(captain_id):
            raise ServiceUnavailableError("The authenticated captain account does not exist")
        return self.repository.create(
            captain_id, normalize_team_name(data["name"]), data.get("city", "").strip()
        )

    def transfer_captain_team(self, captain_id: int, team_id: int, identifier: str) -> TeamRecord:
        with self.atomic():
            team = self.repository.by_id(team_id, lock=True)
            if team is None:
                raise NotFoundError("Team not found")
            state = Team(team.id, team.captain_id)
            state.require_captain(captain_id, transfer=True)
            new_captain = self.active_user_id(identifier)
            if new_captain is None:
                raise NotFoundError("Active user not found")
            state.transfer(new_captain)
            return self.repository.transfer(team.id, state.captain_id)

    def update_captain_team(self, captain_id: int, team_id: int, changes: dict) -> TeamRecord:
        team = self.repository.by_id(team_id)
        if team is None:
            raise NotFoundError("Team not found")
        state = Team(team.id, team.captain_id)
        state.require_captain(captain_id)
        normalized = state.normalize_changes(changes)
        return self.repository.update(team.id, normalized)
