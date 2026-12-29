from typing import Protocol
from uuid import UUID

from apps.discipline.domain.dismissals import CardEvent, DismissalPlan, DismissalPolicy
from apps.discipline.domain.policies import validate_reason


class DisciplineOperations(Protocol):
    def validate_reason(self, regulation: dict, data: dict) -> bool: ...
    def require_not_dismissed(self, active_red: bool) -> None: ...
    def reconcile(
        self, cautions: list[CardEvent], dismissals: list[CardEvent], voided_ids: set[UUID]
    ) -> DismissalPlan: ...


class DisciplineService:
    def __init__(self, policy: DismissalPolicy):
        self.policy = policy

    def validate_reason(self, regulation: dict, data: dict) -> bool:
        return validate_reason(regulation, data)

    def require_not_dismissed(self, active_red: bool) -> None:
        self.policy.require_not_dismissed(active_red)

    def reconcile(
        self, cautions: list[CardEvent], dismissals: list[CardEvent], voided_ids: set[UUID]
    ) -> DismissalPlan:
        return self.policy.reconcile(cautions, dismissals, voided_ids)
