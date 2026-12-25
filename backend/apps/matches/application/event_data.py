from dataclasses import asdict, dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class AppendEventData:
    """Данные записи события для внутренних сценариев, без HTTP-схемы."""

    id: UUID
    device_id: UUID
    client_seq: int
    type: str
    lease_token: UUID
    entry_id: int | None = None
    entry_player_id: int | None = None
    related_entry_player_id: int | None = None
    assistant_entry_player_id: int | None = None
    goalkeeper_entry_player_id: int | None = None
    linked_event_id: UUID | None = None
    shot_outcome: str | None = None
    goal_kind: str | None = None
    restart_kind: str | None = None
    shootout_number: int | None = None
    reason_code: str | None = None
    reason_note: str | None = None
    period: str | None = None
    clock_ms: int | None = None
    minute: int | None = None
    second: int | None = None
    client_created_at: datetime | None = None
    target_event_id: UUID | None = None
    needs_review: bool = False

    def as_payload(self) -> dict:
        return asdict(self)
