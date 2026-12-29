from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class CorrectionRecord:
    match_id: int
    target_event_id: UUID
    void_event_id: UUID
    replacement_event_id: UUID | None
    organization_id: int
    actor_user_id: int
    reason: str


class CorrectionWriter(Protocol):
    def record(self, correction: CorrectionRecord) -> None: ...
