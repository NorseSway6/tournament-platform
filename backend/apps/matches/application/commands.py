from uuid import UUID

from apps.identity_access.application.actor import ActorContext
from apps.matches.application.access import MatchAccess
from apps.matches.application.public import MatchesOperations


class MatchCommands:
    """Вход для команд аутентифицированного пользователя; системные сценарии используют внутренний порт."""

    def __init__(self, operations: MatchesOperations, access: MatchAccess):
        self.operations = operations
        self.access = access

    def acquire(self, actor: ActorContext, match_id: int):
        self.access.require_judge(actor, match_id)
        return self.operations.acquire_match_lease(match_id, actor.user_id)

    def renew(self, actor: ActorContext, match_id: int, token: UUID):
        self.access.require_judge(actor, match_id)
        return self.operations.renew_match_lease(match_id, actor.user_id, token)

    def release(self, actor: ActorContext, match_id: int, token: UUID):
        self.access.require_judge(actor, match_id)
        return self.operations.release_match_lease(match_id, actor.user_id, token)

    def takeover(self, actor: ActorContext, match_id: int):
        self.access.require_takeover(actor, match_id)
        return self.operations.takeover_match_lease(match_id, actor.user_id)

    def append(self, actor: ActorContext, match_id: int, data: dict):
        self.access.require_judge(actor, match_id)
        return self.operations.append_match_event(match_id, actor.user_id, data)

    def append_batch(self, actor: ActorContext, match_id: int, events: list[dict], token: UUID):
        self.access.require_judge(actor, match_id)
        return self.operations.append_match_events(match_id, actor.user_id, events, token)

    def confirm(self, actor: ActorContext, match_id: int, token: UUID):
        self.access.require_judge(actor, match_id)
        return self.operations.confirm_match(match_id, actor.user_id, token)

    def open_lineups(self, actor: ActorContext, match_id: int):
        self.access.require_organizer(actor, match_id)
        return self.operations.open_organizer_match_lineups(match_id)

    def cancel(self, actor: ActorContext, match_id: int):
        self.access.require_organizer(actor, match_id)
        return self.operations.cancel_organizer_match(match_id)

    def postpone(self, actor: ActorContext, match_id: int):
        self.access.require_organizer(actor, match_id)
        return self.operations.postpone_organizer_match(match_id)

    def technical(
        self, actor: ActorContext, match_id: int, home_score: int, away_score: int, result_type: str
    ):
        self.access.require_organizer(actor, match_id)
        return self.operations.set_organizer_match_technical_result(
            match_id, home_score, away_score, result_type
        )

    def close(self, actor: ActorContext, match_id: int, home_score: int, away_score: int):
        self.access.require_organizer(actor, match_id)
        return self.operations.close_organizer_live_match(match_id, home_score, away_score)

    def correct(
        self,
        actor: ActorContext,
        match_id: int,
        event_id: UUID,
        action: str,
        replacement: dict | None,
        reason: str,
    ):
        self.access.require_organizer(actor, match_id)
        return self.operations.correct_organizer_match_event(
            match_id, actor.user_id, event_id, action, replacement, reason
        )
