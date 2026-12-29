from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class EventClock:
    milliseconds: int | None
    minute: int | None
    second: int | None

    def normalized(self) -> "EventClock":
        milliseconds = self.milliseconds
        if milliseconds is None and (self.minute is not None or self.second is not None):
            milliseconds = (self.minute or 0) * 60_000 + (self.second or 0) * 1_000
        if milliseconds is None:
            return self
        return EventClock(milliseconds, milliseconds // 60_000, (milliseconds % 60_000) // 1_000)


@dataclass(frozen=True)
class MatchEvent:
    id: UUID
    match_id: int
    seq: int
    device_id: UUID | None
    client_seq: int | None
    type: str
    entry_id: int | None
    player_id: int | None
    related_player_id: int | None
    assistant_id: int | None
    goalkeeper_id: int | None
    linked_event_id: UUID | None
    shot_outcome: str | None
    goal_kind: str | None
    restart_kind: str | None
    shootout_number: int | None
    card_reason: str | None
    reason_note: str
    derived_from_event_id: UUID | None
    period: str | None
    clock_ms: int | None
    minute: int | None
    second: int | None
    client_created_at: datetime | None
    target_event_id: UUID | None
    needs_review: bool
    source: str

    def matches_submission(self, match_id: int, data: dict) -> bool:
        fields = {
            "device_id": "device_id",
            "client_seq": "client_seq",
            "type": "type",
            "entry_id": "entry_id",
            "player_id": "entry_player_id",
            "related_player_id": "related_entry_player_id",
            "assistant_id": "assistant_entry_player_id",
            "goalkeeper_id": "goalkeeper_entry_player_id",
            "linked_event_id": "linked_event_id",
            "shot_outcome": "shot_outcome",
            "goal_kind": "goal_kind",
            "restart_kind": "restart_kind",
            "shootout_number": "shootout_number",
            "card_reason": "reason_code",
            "period": "period",
            "clock_ms": "clock_ms",
            "needs_review": "needs_review",
            "minute": "minute",
            "second": "second",
            "client_created_at": "client_created_at",
            "target_event_id": "target_event_id",
        }
        return (
            self.match_id == match_id
            and self.reason_note == (data["reason_note"] or "")
            and all(getattr(self, field) == data.get(key) for field, key in fields.items())
        )
