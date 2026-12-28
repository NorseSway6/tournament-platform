from collections.abc import Callable

from apps.common.errors import ForbiddenError, NotFoundError
from apps.identity_access.application.actor import ActorContext


class TournamentAccess:
    def __init__(
        self,
        tournament_scope: Callable[[ActorContext, int], bool | None],
        stage_tournament: Callable[[int], int | None],
        group_stage: Callable[[int], int | None],
        round_stage: Callable[[int], int | None],
    ):
        self.tournament_scope = tournament_scope
        self.stage_tournament = stage_tournament
        self.group_stage = group_stage
        self.round_stage = round_stage

    def require_tournament(self, actor: ActorContext, tournament_id: int) -> None:
        allowed = self.tournament_scope(actor, tournament_id)
        if allowed is None:
            raise NotFoundError("Tournament not found")
        if not allowed:
            raise ForbiddenError("Organizer access to this tournament is required")

    def require_stage(self, actor: ActorContext, stage_id: int) -> None:
        tournament_id = self.stage_tournament(stage_id)
        if tournament_id is None:
            raise NotFoundError("Stage not found")
        self.require_tournament(actor, tournament_id)

    def require_group(self, actor: ActorContext, group_id: int) -> None:
        stage_id = self.group_stage(group_id)
        if stage_id is None:
            raise NotFoundError("Group not found")
        self.require_stage(actor, stage_id)

    def require_round(self, actor: ActorContext, round_id: int) -> None:
        stage_id = self.round_stage(round_id)
        if stage_id is None:
            raise NotFoundError("Round not found")
        self.require_stage(actor, stage_id)
