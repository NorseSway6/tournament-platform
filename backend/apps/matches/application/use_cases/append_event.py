from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Protocol, TypedDict
from uuid import UUID

from apps.common.errors import ConflictError
from apps.matches.application.dto import BatchResult, EventView
from apps.matches.domain.entities import Match
from apps.matches.domain.event import MatchEvent
from apps.matches.domain.event_validation import EventValidationContext, EventValidator
from apps.matches.domain.protocol import normalize_event_clock
from apps.matches.domain.scoring import ScoreCalculator


class AppendResult(TypedDict):
    event: EventView
    generated_events: list[EventView]
    home_score: int | None
    away_score: int | None
    last_seq: int


class ProtocolRepository(Protocol):
    def lock_match(self, match_id: int) -> Match: ...
    def save_match(self, match: Match) -> None: ...
    def existing_event(self, match_id: int, data: dict) -> MatchEvent | None: ...
    def validation_context(self, match: Match, data: dict) -> EventValidationContext: ...
    def validate_card(self, match_id: int, data: dict) -> None: ...
    def create_event(self, match: Match, data: dict) -> MatchEvent: ...
    def generated_events(self, event_id: UUID) -> list[EventView]: ...
    def cancel_penalty_shots(self, match_id: int, target_id: UUID) -> list[EventView]: ...
    def reconcile_cards(self, match_id: int) -> list[EventView]: ...
    def score_inputs(self, match_id: int) -> list[dict]: ...
    def event_view(self, event_id: UUID) -> EventView: ...
    def last_seq(self, match_id: int) -> int: ...


class AppendMatchEvent:
    def __init__(
        self,
        repository: ProtocolRepository,
        atomic: Callable[[], AbstractContextManager],
        clock: Callable[[], datetime],
        validator: EventValidator,
        calculator: ScoreCalculator,
    ):
        self.repository = repository
        self.atomic = atomic
        self.clock = clock
        self.validator = validator
        self.calculator = calculator

    def _response(
        self, event: MatchEvent, match: Match, generated: list[EventView]
    ) -> AppendResult:
        return {
            "event": self.repository.event_view(event.id),
            "generated_events": generated,
            "home_score": match.result.home_score,
            "away_score": match.result.away_score,
            "last_seq": self.repository.last_seq(match.id),
        }

    def execute(self, match_id: int, judge_id: int, event_data: dict) -> tuple[AppendResult, bool]:
        event_data = dict(event_data)
        lease_token = event_data.pop("lease_token")
        normalize_event_clock(event_data)
        generated = []
        repo = self.repository
        with self.atomic():
            match = repo.lock_match(match_id)
            match.lease.require(lease_token, judge_id, self.clock())
            existing = repo.existing_event(match_id, event_data)
            if existing is not None:
                if not existing.matches_submission(match_id, event_data):
                    raise ConflictError(
                        "Device sequence or event ID already exists with different data",
                        code="event_conflict",
                    )
                match.lease.renew(self.clock())
                repo.save_match(match)
                return self._response(existing, match, repo.generated_events(existing.id)), False
            match.require_status(
                ("live",), "Events can only be added to a live match", "match_not_live"
            )
            context = repo.validation_context(match, event_data)
            self.validator.validate_play(context, event_data)
            repo.validate_card(match.id, event_data)
            self.validator.validate_revision(context, event_data)
            target = context.target
            event = repo.create_event(match, event_data)
            if event.type == "void" and target is not None and target.type == "penalty_awarded":
                generated.extend(repo.cancel_penalty_shots(match.id, target.id))
            if event.type == "yellow" or (
                event.type == "void" and target is not None and target.type == "yellow"
            ):
                generated = repo.reconcile_cards(match.id)
            result = self.calculator(
                match.home_entry_id, match.away_entry_id, repo.score_inputs(match.id)
            )
            match.record_score(result, event.type, self.clock())
            match.lease.renew(self.clock())
            repo.save_match(match)
            return self._response(event, match, generated), True

    def execute_batch(
        self, match_id: int, judge_id: int, events_data: list[dict], lease_token: UUID
    ) -> tuple[BatchResult, bool]:
        results = []
        created_any = False
        with self.atomic():
            match = self.repository.lock_match(match_id)
            match.lease.require(lease_token, judge_id, self.clock())
            for item in events_data:
                result, created = self.execute(
                    match_id, judge_id, {**item, "lease_token": lease_token}
                )
                results.append(result["event"])
                results.extend(result["generated_events"])
                created_any = created_any or created
            match = self.repository.lock_match(match_id)
            return {
                "items": results,
                "home_score": match.result.home_score,
                "away_score": match.result.away_score,
                "last_seq": self.repository.last_seq(match_id),
            }, created_any
