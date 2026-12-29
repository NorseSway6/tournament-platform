from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Protocol

from apps.common.errors import NotFoundError
from apps.tournaments.application.dto import TournamentRecord
from apps.tournaments.domain.entities import Regulation, Tournament


class TournamentStateRepository(Protocol):
    def lock(self, tournament_id: int) -> TournamentRecord | None: ...
    def save_status(self, tournament_id: int, status: str) -> TournamentRecord: ...
    def save_regulation(self, tournament_id: int, regulation: dict) -> TournamentRecord: ...


class TournamentLifecycle:
    def __init__(
        self, repository: TournamentStateRepository, atomic: Callable[[], AbstractContextManager]
    ):
        self.repository = repository
        self.atomic = atomic

    def _locked(self, tournament_id: int) -> TournamentRecord:
        tournament = self.repository.lock(tournament_id)
        if tournament is None:
            raise NotFoundError("Tournament not found")
        return tournament

    def transition(
        self, tournament_id: int, allowed_from: tuple[str, ...], target_status: str, message: str
    ) -> TournamentRecord:
        with self.atomic():
            tournament = self._locked(tournament_id)
            state = Tournament(tournament.id, tournament.status)
            state.transition(allowed_from, target_status, message)
            return self.repository.save_status(tournament.id, state.status)

    def replace_regulation(self, tournament_id: int, regulation: dict) -> TournamentRecord:
        rules = Regulation(regulation)
        with self.atomic():
            tournament = self._locked(tournament_id)
            Tournament(tournament.id, tournament.status).require_regulation_editable()
            return self.repository.save_regulation(tournament.id, rules.data)

    def open_registration(self, tournament_id: int) -> TournamentRecord:
        return self.transition(
            tournament_id,
            ("draft",),
            "registration",
            "Only a draft tournament can open registration",
        )

    def start(self, tournament_id: int) -> TournamentRecord:
        return self.transition(
            tournament_id,
            ("registration",),
            "ongoing",
            "Only a tournament in registration can be started",
        )

    def finish(self, tournament_id: int) -> TournamentRecord:
        return self.transition(
            tournament_id, ("ongoing",), "finished", "Only an ongoing tournament can be finished"
        )
