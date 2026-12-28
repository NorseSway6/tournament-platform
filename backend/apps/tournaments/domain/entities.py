from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from apps.common.errors import ConflictError, DomainValidationError
from apps.tournaments.domain.policies import _validate_regulation


class TournamentStatus(StrEnum):
    DRAFT = "draft"
    REGISTRATION = "registration"
    ONGOING = "ongoing"
    FINISHED = "finished"


@dataclass(frozen=True)
class Regulation:
    data: dict

    def __post_init__(self) -> None:
        _validate_regulation(self.data)


@dataclass
class Tournament:
    id: int
    status: str

    def transition(self, allowed_from: tuple[str, ...], target: str, message: str) -> None:
        if self.status not in allowed_from:
            raise ConflictError(message, code="invalid_status_transition")
        self.status = target

    def require_regulation_editable(self) -> None:
        if self.status not in (TournamentStatus.DRAFT, TournamentStatus.REGISTRATION):
            raise ConflictError(
                "Tournament regulation is frozen after the tournament starts",
                code="regulation_frozen",
            )


@dataclass(frozen=True)
class Stage:
    id: int
    kind: str

    @property
    def is_group_stage(self) -> bool:
        return self.kind == "groups"

    def require_groups(self) -> None:
        if not self.is_group_stage:
            raise ConflictError(
                "Groups can only be managed in a groups stage", code="not_groups_stage"
            )


class GroupAssignmentPolicy(Protocol):
    def validate_unique(self, entry_ids: list[int]) -> None: ...
    def validate_accepted(self, entry_ids: list[int], accepted_ids: set[int]) -> None: ...
    def require_unassigned(self, already_assigned: bool) -> None: ...


class GroupAssignments:
    def validate_unique(self, entry_ids: list[int]) -> None:
        if len(set(entry_ids)) != len(entry_ids):
            raise DomainValidationError("An entry can only be assigned once per group")

    def validate_accepted(self, entry_ids: list[int], accepted_ids: set[int]) -> None:
        if set(entry_ids) != accepted_ids:
            raise DomainValidationError("Every entry must be accepted in the group's tournament")

    def require_unassigned(self, already_assigned: bool) -> None:
        if already_assigned:
            raise ConflictError(
                "An entry is already assigned to another group of this stage",
                code="entry_already_in_group",
            )
