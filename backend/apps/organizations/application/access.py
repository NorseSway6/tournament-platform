from collections.abc import Callable

from apps.common.errors import ForbiddenError, NotFoundError
from apps.identity_access.application.actor import ActorContext


class OrganizationAccess:
    def __init__(self, exists: Callable[[int], bool], is_organizer: Callable[[int, int], bool]):
        self.exists = exists
        self.is_organizer = is_organizer

    def require(
        self, actor: ActorContext, organization_id: int, *, require_exists: bool = False
    ) -> None:
        if require_exists and not self.exists(organization_id):
            raise NotFoundError("Organization not found")
        if actor.is_platform_admin or self.is_organizer(actor.user_id, organization_id):
            return
        if not self.exists(organization_id):
            raise NotFoundError("Organization not found")
        raise ForbiddenError("Organizer access to this organization is required")
