from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Protocol

from apps.common.errors import (
    ConflictError,
    DomainValidationError,
    ForbiddenError,
    NotFoundError,
    ServiceUnavailableError,
)
from apps.teams.domain.policies import normalize_team_name


class TeamState(Protocol):
    id: int
    captain_id: int


class TeamRepository(Protocol):
    def create(self, captain_id: int, name: str, city: str) -> TeamState: ...
    def by_id(self, team_id: int, *, lock: bool = False) -> TeamState | None: ...
    def transfer(self, team: TeamState, captain_id: int) -> None: ...
    def update(self, team: TeamState, changes: dict) -> None: ...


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

    def create_captain_team(self, captain_id: int, data: dict) -> TeamState:
        if not self.user_exists(captain_id):
            raise ServiceUnavailableError("The authenticated captain account does not exist")
        return self.repository.create(
            captain_id, normalize_team_name(data["name"]), data.get("city", "").strip()
        )

    def transfer_captain_team(self, captain_id: int, team_id: int, identifier: str) -> TeamState:
        with self.atomic():
            team = self.repository.by_id(team_id, lock=True)
            if team is None:
                raise NotFoundError("Team not found")
            if team.captain_id != captain_id:
                raise ForbiddenError("Only the current captain can transfer the team")
            new_captain = self.active_user_id(identifier)
            if new_captain is None:
                raise NotFoundError("Active user not found")
            if team.captain_id == new_captain:
                raise ConflictError("User is already the team captain", code="already_captain")
            self.repository.transfer(team, new_captain)
            return team

    def update_captain_team(self, captain_id: int, team_id: int, changes: dict) -> TeamState:
        team = self.repository.by_id(team_id)
        if team is None:
            raise NotFoundError("Team not found")
        if team.captain_id != captain_id:
            raise ForbiddenError("The authenticated captain does not own this team")
        if not changes:
            raise DomainValidationError("At least one field must be provided")
        normalized = {}
        if "name" in changes:
            normalized["name"] = normalize_team_name(changes["name"])
        if "city" in changes:
            normalized["city"] = (changes["city"] or "").strip()
        self.repository.update(team, normalized)
        return team
