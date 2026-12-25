from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Protocol
from uuid import UUID

from apps.common.errors import ConflictError
from apps.matches.domain.protocol import normalize_event_clock, same_event


class MatchState(Protocol):
    id: int
    status: str


class EventState(Protocol):
    id: UUID
    type: str


class ProtocolRepository(Protocol):
    def lock_match(self, match_id: int) -> MatchState: ...
    def require_lease(self, match: MatchState, token: UUID, judge_id: int) -> None: ...
    def renew_lease(self, match: MatchState) -> None: ...
    def existing_event(self, match_id: int, data: dict) -> EventState | None: ...
    def validate_event(self, match: MatchState, data: dict) -> EventState | None: ...
    def create_event(self, match: MatchState, data: dict) -> EventState: ...
    def generated_events(self, event: EventState) -> list[EventState]: ...
    def cancel_penalty_shots(self, match: MatchState, target: EventState) -> list[EventState]: ...
    def reconcile_cards(self, match: MatchState) -> list[EventState]: ...
    def update_result(self, match: MatchState, event: EventState) -> None: ...
    def response(
        self, event: EventState, match: MatchState, generated: list[EventState]
    ) -> dict: ...


class AppendMatchEvent:
    def __init__(
        self, repository: ProtocolRepository, atomic: Callable[[], AbstractContextManager]
    ):
        self.repository = repository
        self.atomic = atomic

    def execute(self, match_id: int, judge_id: int, event_data: dict) -> tuple[dict, bool]:
        lease_token = event_data.pop("lease_token")
        normalize_event_clock(event_data)
        generated = []
        repo = self.repository
        with self.atomic():
            match = repo.lock_match(match_id)
            repo.require_lease(match, lease_token, judge_id)
            existing = repo.existing_event(match_id, event_data)
            if existing is not None:
                if not same_event(existing, match_id, event_data):
                    raise ConflictError(
                        "Device sequence or event ID already exists with different data",
                        code="event_conflict",
                    )
                repo.renew_lease(match)
                return repo.response(existing, match, repo.generated_events(existing)), False
            if match.status != "live":
                raise ConflictError(
                    "Events can only be added to a live match", code="match_not_live"
                )
            target = repo.validate_event(match, event_data)
            event = repo.create_event(match, event_data)
            if event.type == "void" and target is not None and target.type == "penalty_awarded":
                generated.extend(repo.cancel_penalty_shots(match, target))
            if event.type == "yellow" or (
                event.type == "void" and target is not None and target.type == "yellow"
            ):
                generated = repo.reconcile_cards(match)
            repo.update_result(match, event)
            repo.renew_lease(match)
            return repo.response(event, match, generated), True
