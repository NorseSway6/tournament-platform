from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class PlayerEligibility:
    entries: dict[int, int]
    eligible: set[tuple[int, int]]


class PlayerEligibilityReader(Protocol):
    def __call__(self, match_id: int, player_ids: set[int]) -> PlayerEligibility: ...
