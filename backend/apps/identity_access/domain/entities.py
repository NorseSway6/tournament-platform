from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from apps.identity_access.domain.policies import InvalidCredentialsError


@dataclass(frozen=True)
class UserAccount:
    id: int
    is_active: bool


@dataclass(frozen=True)
class TokenSession:
    id: UUID
    expires_at: datetime
    account: UserAccount

    def require_refreshable(self, now: datetime) -> None:
        if self.expires_at <= now or not self.account.is_active:
            raise InvalidCredentialsError("Refresh token is invalid or expired")
