from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Protocol

from apps.common.errors import ConflictError, DomainValidationError, NotFoundError
from apps.tournaments.application.dto import TournamentRecord
from apps.tournaments.domain.entities import Regulation, TournamentStatus
from apps.tournaments.domain.policies import _validate_dates


class TournamentRepository(Protocol):
    def organization_exists(self, organization_id: int) -> bool: ...
    def create(self, organization_id: int, data: dict) -> TournamentRecord: ...
    def lock(self, tournament_id: int) -> TournamentRecord | None: ...
    def update(self, tournament_id: int, data: dict) -> TournamentRecord: ...
    def exists(self, tournament_id: int) -> bool: ...
    def has_entries_or_matches(self, tournament_id: int) -> bool: ...
    def delete(self, tournament_id: int) -> None: ...


class TournamentManagement:
    def __init__(
        self, repository: TournamentRepository, atomic: Callable[[], AbstractContextManager]
    ):
        self.repository = repository
        self.atomic = atomic

    def create(self, data: dict) -> TournamentRecord:
        _validate_dates(data)
        Regulation(data.get("regulation", {}))
        values = dict(data)
        organization_id = values.pop("organization_id", None)
        if organization_id is None or not self.repository.organization_exists(organization_id):
            raise NotFoundError("Organization not found")
        values["status"] = TournamentStatus.DRAFT
        with self.atomic():
            return self.repository.create(organization_id, values)

    def update(self, tournament_id: int, data: dict) -> TournamentRecord:
        if not data:
            raise DomainValidationError("At least one field must be provided")
        if "status" in data or "regulation" in data:
            raise DomainValidationError(
                "Use the explicit transition or regulation endpoints for these fields"
            )
        with self.atomic():
            row = self.repository.lock(tournament_id)
            if row is None:
                raise NotFoundError("Tournament not found")
            _validate_dates(
                {
                    "starts_on": data.get("starts_on", row.starts_on),
                    "ends_on": data.get("ends_on", row.ends_on),
                }
            )
            return self.repository.update(tournament_id, data)

    def delete(self, tournament_id: int) -> None:
        if not self.repository.exists(tournament_id):
            raise NotFoundError("Tournament not found")
        if self.repository.has_entries_or_matches(tournament_id):
            raise ConflictError(
                "Tournament with entries or matches cannot be deleted", code="tournament_in_use"
            )
        self.repository.delete(tournament_id)
