from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Protocol

from apps.common.errors import NotFoundError
from apps.tournaments.application.dto import GroupEntryView
from apps.tournaments.domain.entities import GroupAssignmentPolicy, Stage


@dataclass(frozen=True)
class GroupContext:
    id: int
    stage_id: int
    stage_kind: str
    tournament_id: int


class GroupAssignmentRepository(Protocol):
    def group(self, group_id: int) -> GroupContext | None: ...
    def accepted(self, tournament_id: int, entry_ids: list[int]) -> set[int]: ...
    def assigned_elsewhere(self, group: GroupContext, entry_ids: list[int]) -> bool: ...
    def replace(self, group_id: int, entry_ids: list[int]) -> None: ...
    def entries(self, group_id: int) -> list[GroupEntryView]: ...


class GroupAssignmentUseCases:
    def __init__(
        self,
        repository: GroupAssignmentRepository,
        policy: GroupAssignmentPolicy,
        atomic: Callable[[], AbstractContextManager],
    ):
        self.repository = repository
        self.policy = policy
        self.atomic = atomic

    def _group(self, group_id: int) -> GroupContext:
        group = self.repository.group(group_id)
        if group is None:
            raise NotFoundError("Group not found")
        Stage(group.stage_id, group.stage_kind).require_groups()
        return group

    def list(self, group_id: int) -> list[GroupEntryView]:
        self._group(group_id)
        return self.repository.entries(group_id)

    def replace(self, group_id: int, entry_ids: list[int]) -> list[GroupEntryView]:
        group = self._group(group_id)
        self.policy.validate_unique(entry_ids)
        self.policy.validate_accepted(
            entry_ids, self.repository.accepted(group.tournament_id, entry_ids)
        )
        self.policy.require_unassigned(self.repository.assigned_elsewhere(group, entry_ids))
        with self.atomic():
            self.repository.replace(group_id, entry_ids)
        return self.list(group_id)
