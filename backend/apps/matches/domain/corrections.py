from typing import Protocol

from apps.common.errors import ConflictError, DomainValidationError
from apps.matches.domain.event import EventClock, MatchEvent
from apps.matches.domain.event_validation import validate_player_event_fields


class CorrectionPolicy(Protocol):
    def validate_request(self, action: str, replacement: dict | None, reason: str) -> str: ...
    def require_correctable(self, event: MatchEvent, voided: bool) -> None: ...
    def prepare_replacement(self, replacement: dict, participants: set[int]) -> dict: ...
    def validate_replacement_players(
        self, replacement: dict, player_entries: dict[int, int]
    ) -> None: ...


class ProtocolCorrectionPolicy:
    def validate_request(self, action: str, replacement: dict | None, reason: str) -> str:
        reason = reason.strip()
        if not reason:
            raise DomainValidationError("A correction reason is required")
        if action not in ("void", "replace"):
            raise DomainValidationError("action must be void or replace")
        if (action == "replace") != (replacement is not None):
            raise DomainValidationError("replacement is required only for action=replace")
        return reason

    def require_correctable(self, event: MatchEvent, voided: bool) -> None:
        if event.type in ("void", "review_ok"):
            raise ConflictError(
                "Only original protocol events can be corrected", code="event_not_original"
            )
        if event.derived_from_event_id is not None:
            raise ConflictError(
                "A generated dismissal can only be corrected by correcting its caution",
                code="derived_event_correction_forbidden",
            )
        if voided:
            raise ConflictError("Event has already been voided", code="event_voided")

    def prepare_replacement(self, replacement: dict, participants: set[int]) -> dict:
        replacement = dict(replacement)
        clock = EventClock(
            replacement.get("clock_ms"), replacement.get("minute"), replacement.get("second")
        ).normalized()
        replacement.update(clock_ms=clock.milliseconds, minute=clock.minute, second=clock.second)
        entry_id = replacement.get("entry_id")
        if entry_id is not None and entry_id not in participants:
            raise DomainValidationError("Event entry must be a match participant")
        validate_player_event_fields(
            replacement["type"], entry_id, replacement.get("entry_player_id")
        )
        return replacement

    def validate_replacement_players(
        self, replacement: dict, player_entries: dict[int, int]
    ) -> None:
        entry_id = replacement.get("entry_id")
        player_id = replacement.get("entry_player_id")
        related_id = replacement.get("related_entry_player_id")
        if player_id is not None and (
            entry_id is None or player_entries.get(player_id) != entry_id
        ):
            raise DomainValidationError("entry_player_id must belong to entry_id")
        if replacement["type"] == "sub":
            if player_id is None or related_id is None or player_id == related_id:
                raise DomainValidationError("Substitution requires two different players")
            if player_entries.get(related_id) != entry_id:
                raise DomainValidationError("related_entry_player_id must belong to entry_id")
