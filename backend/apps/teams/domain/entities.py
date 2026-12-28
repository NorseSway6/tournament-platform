from dataclasses import dataclass

from apps.common.errors import ConflictError, DomainValidationError, ForbiddenError
from apps.teams.domain.policies import normalize_team_name


@dataclass
class Team:
    id: int
    captain_id: int

    def require_captain(self, actor_id: int, *, transfer: bool = False) -> None:
        if self.captain_id != actor_id:
            message = (
                "Only the current captain can transfer the team"
                if transfer
                else "The authenticated captain does not own this team"
            )
            raise ForbiddenError(message)

    def transfer(self, new_captain_id: int) -> None:
        if self.captain_id == new_captain_id:
            raise ConflictError("User is already the team captain", code="already_captain")
        self.captain_id = new_captain_id

    def normalize_changes(self, changes: dict) -> dict:
        if not changes:
            raise DomainValidationError("At least one field must be provided")
        normalized = {}
        if "name" in changes:
            normalized["name"] = normalize_team_name(changes["name"])
        if "city" in changes:
            normalized["city"] = (changes["city"] or "").strip()
        return normalized


@dataclass(frozen=True)
class Player:
    id: int
    user_id: int | None

    def require_captain_photo_editable(self) -> None:
        if self.user_id is not None:
            raise PermissionError("A player with a linked account manages their own photo")
