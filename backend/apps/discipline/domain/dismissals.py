from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from apps.common.errors import DomainValidationError


@dataclass(frozen=True)
class CardEvent:
    id: UUID
    entry_id: int | None
    player_id: int | None
    seq: int
    derived_from_event_id: UUID | None = None

    @property
    def player_key(self) -> tuple[int | None, int | None]:
        return self.entry_id, self.player_id


@dataclass(frozen=True)
class DismissalPlan:
    void_ids: tuple[UUID, ...]
    caution_ids: tuple[UUID, ...]


class DismissalPolicy(Protocol):
    def reconcile(
        self, cautions: list[CardEvent], dismissals: list[CardEvent], voided_ids: set[UUID]
    ) -> DismissalPlan: ...

    def require_not_dismissed(self, active_red: bool) -> None: ...


class SecondCautionPolicy:
    def require_not_dismissed(self, active_red: bool) -> None:
        if active_red:
            raise DomainValidationError("A sent-off player cannot receive another card")

    def reconcile(
        self, cautions: list[CardEvent], dismissals: list[CardEvent], voided_ids: set[UUID]
    ) -> DismissalPlan:
        by_player: dict[tuple[int | None, int | None], list[CardEvent]] = {}
        for caution in sorted(cautions, key=lambda event: event.seq):
            if caution.id not in voided_ids:
                by_player.setdefault(caution.player_key, []).append(caution)
        expected = {key: events[1].id for key, events in by_player.items() if len(events) >= 2}
        void_ids = tuple(
            event.id
            for event in dismissals
            if event.id not in voided_ids
            and event.derived_from_event_id is not None
            and expected.get(event.player_key) != event.derived_from_event_id
        )
        inactive = voided_ids | set(void_ids)
        active_players = {event.player_key for event in dismissals if event.id not in inactive}
        active_sources = {
            event.derived_from_event_id for event in dismissals if event.id not in inactive
        }
        return DismissalPlan(
            void_ids,
            tuple(
                source
                for key, source in expected.items()
                if key not in active_players and source not in active_sources
            ),
        )
