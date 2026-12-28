from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class PlayerOwner:
    id: int
    user_id: int | None
    created_by_id: int | None


class PlayerRegistry(Protocol):
    def owners(self, player_ids: list[int]) -> dict[int, PlayerOwner]: ...
    def create(self, captain_id: int, data: dict) -> int: ...
