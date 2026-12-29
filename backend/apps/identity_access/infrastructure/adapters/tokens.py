import secrets
from uuid import UUID

from django.core import signing

from apps.identity_access.domain.policies import ACCESS_TOKEN_TTL_SECONDS

ACCESS_TOKEN_SALT = "football-platform.access"


class DjangoTokenCodec:
    def sign(self, user_id: int, session_id: UUID) -> str:
        return signing.dumps(
            {"user_id": user_id, "session_id": str(session_id)},
            salt=ACCESS_TOKEN_SALT,
            compress=True,
        )

    def decode(self, token: str) -> dict | None:
        try:
            payload = signing.loads(token, salt=ACCESS_TOKEN_SALT, max_age=ACCESS_TOKEN_TTL_SECONDS)
        except signing.BadSignature:
            return None
        return payload if isinstance(payload, dict) else None

    def new_refresh_token(self) -> str:
        return secrets.token_urlsafe(48)
