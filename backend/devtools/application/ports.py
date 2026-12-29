from dataclasses import dataclass
from typing import Literal, Protocol


class DemoDataError(Exception):
    """Демонстрационный набор неполон."""


@dataclass(frozen=True)
class DemoData:
    organization_id: int
    tournament_id: int
    entry_ids: tuple[int, ...]
    player_ids: tuple[tuple[int, ...], ...]
    match_ids: tuple[int, ...]
    referee_id: int


@dataclass(frozen=True)
class SeedResult:
    status: Literal["existing", "created", "reset"]
    data: DemoData | None = None


class DemoRepository(Protocol):
    def exists(self) -> bool: ...
    def create(self) -> DemoData: ...
    def reset(self) -> DemoData: ...
    def save_lineups(self, data: DemoData) -> None: ...
