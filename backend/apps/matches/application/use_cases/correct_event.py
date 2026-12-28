from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Protocol, TypedDict
from uuid import UUID

from apps.audit.application.public import CorrectionRecord, CorrectionWriter
from apps.common.errors import ConflictError, NotFoundError
from apps.matches.application.dto import EventView
from apps.matches.domain.corrections import CorrectionPolicy
from apps.matches.domain.entities import Match
from apps.matches.domain.event import MatchEvent
from apps.matches.domain.event_validation import EventValidationContext, EventValidator
from apps.matches.domain.scoring import ScoreCalculator


class CorrectionResult(TypedDict):
    match_id: int
    voided_event_id: str
    replacement_event: EventView | None
    generated_events: list[EventView]
    home_score: int | None
    away_score: int | None
    status: str
    reason: str


class CorrectionRepository(Protocol):
    def lock_match(self, match_id: int) -> Match: ...
    def save_match(self, match: Match) -> None: ...
    def by_id(self, event_id: UUID) -> MatchEvent | None: ...
    def is_voided(self, match_id: int, event_id: UUID) -> bool: ...
    def generated_dismissal_ids(self, target: MatchEvent) -> set[UUID]: ...
    def validation_context(self, match: Match, data: dict) -> EventValidationContext: ...
    def validate_card(
        self, match_id: int, data: dict, *, ignored_event_ids: set[UUID] | None = None
    ) -> None: ...
    def append_void(self, match_id: int, target_id: UUID) -> UUID: ...
    def append_replacement(self, match_id: int, replacement: dict) -> EventView: ...
    def cancel_penalty_shots(self, match_id: int, target_id: UUID) -> list[EventView]: ...
    def reconcile_cards(self, match_id: int) -> list[EventView]: ...
    def score_inputs(self, match_id: int) -> list[dict]: ...
    def organization_id(self, match_id: int) -> int: ...


class CorrectMatchEvent:
    def __init__(
        self,
        repository: CorrectionRepository,
        writer: CorrectionWriter,
        policy: CorrectionPolicy,
        validator: EventValidator,
        atomic: Callable[[], AbstractContextManager],
        clock: Callable[[], datetime],
        calculator: ScoreCalculator,
    ):
        self.repository = repository
        self.writer = writer
        self.policy = policy
        self.validator = validator
        self.atomic = atomic
        self.clock = clock
        self.calculator = calculator

    def execute(
        self,
        match_id: int,
        actor_user_id: int,
        event_id: UUID,
        action: str,
        replacement: dict | None,
        reason: str,
    ) -> CorrectionResult:
        reason = self.policy.validate_request(action, replacement, reason)
        repo = self.repository
        with self.atomic():
            match = repo.lock_match(match_id)
            if match.home_entry_id is None or match.away_entry_id is None:
                raise ConflictError(
                    "Both match participants must be assigned", code="participants_missing"
                )
            target = repo.by_id(event_id)
            if target is None:
                raise NotFoundError("Event not found")
            if target.match_id != match_id:
                raise NotFoundError("Event belongs to another match")
            self.policy.require_correctable(target, repo.is_voided(match_id, target.id))
            if replacement is not None:
                replacement = self.policy.prepare_replacement(
                    replacement, {match.home_entry_id, match.away_entry_id}
                )
                ignored_ids = {target.id}
                if target.type == "yellow":
                    ignored_ids.update(repo.generated_dismissal_ids(target))
                repo.validate_card(match_id, replacement, ignored_event_ids=ignored_ids)
                data = {
                    **replacement,
                    "target_event_id": None,
                    "entry_id": replacement.get("entry_id"),
                    "entry_player_id": replacement.get("entry_player_id"),
                }
                context = repo.validation_context(match, data)
                self.policy.validate_replacement_players(replacement, context.player_entries)
                if replacement["type"] not in ("yellow", "red", "sub"):
                    self.validator.validate_play(context, data)
                    repo.validate_card(match_id, data)
                    self.validator.validate_revision(context, data)
            void_id = repo.append_void(match_id, target.id)
            generated = []
            if target.type == "penalty_awarded":
                generated.extend(repo.cancel_penalty_shots(match_id, target.id))
            replacement_event = (
                repo.append_replacement(match_id, replacement) if replacement is not None else None
            )
            replacement_type = replacement["type"] if replacement is not None else None
            if target.type in ("yellow", "red") or replacement_type in ("yellow", "red"):
                generated = repo.reconcile_cards(match_id)
            self.writer.record(
                CorrectionRecord(
                    match_id,
                    target.id,
                    void_id,
                    replacement_event.id if replacement_event else None,
                    repo.organization_id(match_id),
                    actor_user_id,
                    reason,
                )
            )
            match.correct_score(
                self.calculator(
                    match.home_entry_id, match.away_entry_id, repo.score_inputs(match_id)
                ),
                target.type,
                replacement_type,
                self.clock(),
            )
            repo.save_match(match)
            return {
                "match_id": match_id,
                "voided_event_id": str(target.id),
                "replacement_event": replacement_event,
                "generated_events": generated,
                "home_score": match.result.home_score,
                "away_score": match.result.away_score,
                "status": match.status,
                "reason": reason,
            }
