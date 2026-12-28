from dataclasses import dataclass
from typing import Protocol

from apps.common.errors import ForbiddenError, NotFoundError
from apps.identity_access.application.actor import ActorContext


@dataclass(frozen=True)
class MatchPermissions:
    judge: bool
    organizer: bool
    main_referee: bool


class MatchPermissionReader(Protocol):
    def __call__(self, actor: ActorContext, match_id: int) -> MatchPermissions | None: ...


class MatchAccess:
    def __init__(self, reader: MatchPermissionReader):
        self.reader = reader

    def _permissions(self, actor: ActorContext, match_id: int) -> MatchPermissions:
        permissions = self.reader(actor, match_id)
        if permissions is None:
            raise NotFoundError("Match not found")
        return permissions

    def require_judge(self, actor: ActorContext, match_id: int) -> None:
        if not self._permissions(actor, match_id).judge:
            raise ForbiddenError("Judge assignment to this match is required")

    def require_organizer(self, actor: ActorContext, match_id: int) -> None:
        if not self._permissions(actor, match_id).organizer:
            raise ForbiddenError("Organizer access to this match is required")

    def require_takeover(self, actor: ActorContext, match_id: int) -> None:
        permissions = self._permissions(actor, match_id)
        if not (permissions.organizer or permissions.main_referee):
            raise ForbiddenError(
                "Only the main referee or a tournament organizer can take over the lease"
            )
