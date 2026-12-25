from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Protocol

from apps.common.errors import ConflictError, NotFoundError
from apps.tournaments.domain.policies import _validate_regulation


class TournamentState(Protocol):
    id: int
    status: str
    regulation: dict


class TournamentStateRepository(Protocol):
    def lock(self, tournament_id: int) -> TournamentState | None: ...
    def save_status(self, tournament: TournamentState, status: str) -> None: ...
    def save_regulation(self, tournament: TournamentState, regulation: dict) -> None: ...


class TournamentLifecycle:
    def __init__(
        self, repository: TournamentStateRepository, atomic: Callable[[], AbstractContextManager]
    ):
        self.repository = repository
        self.atomic = atomic

    def _locked(self, tournament_id: int) -> TournamentState:
        tournament = self.repository.lock(tournament_id)
        if tournament is None:
            raise NotFoundError("Tournament not found")
        return tournament

    def transition(
        self, tournament_id: int, allowed_from: tuple[str, ...], target_status: str, message: str
    ) -> TournamentState:
        with self.atomic():
            tournament = self._locked(tournament_id)
            if tournament.status not in allowed_from:
                raise ConflictError(message, code="invalid_status_transition")
            self.repository.save_status(tournament, target_status)
            return tournament

    def replace_regulation(self, tournament_id: int, regulation: dict) -> TournamentState:
        _validate_regulation(regulation)
        with self.atomic():
            tournament = self._locked(tournament_id)
            if tournament.status not in ("draft", "registration"):
                raise ConflictError(
                    "Tournament regulation is frozen after the tournament starts",
                    code="regulation_frozen",
                )
            self.repository.save_regulation(tournament, regulation)
            return tournament

    def open_registration(self, tournament_id: int) -> TournamentState:
        return self.transition(
            tournament_id,
            ("draft",),
            "registration",
            "Only a draft tournament can open registration",
        )

    def start(self, tournament_id: int) -> TournamentState:
        return self.transition(
            tournament_id,
            ("registration",),
            "ongoing",
            "Only a tournament in registration can be started",
        )

    def finish(self, tournament_id: int) -> TournamentState:
        return self.transition(
            tournament_id, ("ongoing",), "finished", "Only an ongoing tournament can be finished"
        )
