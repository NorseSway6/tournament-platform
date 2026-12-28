from apps.identity_access.application.ports.auth import (
    AuthRepository,
    Clock,
    Session,
    TokenCodec,
    Transaction,
    UserIdentity,
)
from apps.identity_access.domain.entities import TokenSession, UserAccount
from apps.identity_access.domain.policies import (
    ACCESS_TOKEN_TTL_SECONDS,
    REFRESH_TOKEN_TTL,
    InvalidCredentialsError,
    normalize_registration,
    token_hash,
)


class AuthUseCases:
    def __init__(
        self, repository: AuthRepository, tokens: TokenCodec, transaction: Transaction, clock: Clock
    ):
        self.repository = repository
        self.tokens = tokens
        self.transaction = transaction
        self.clock = clock

    def create_user(self, data: dict) -> UserIdentity:
        return self.repository.create_user(normalize_registration(data))

    def register(self, data: dict) -> dict:
        return self.create_token_pair(self.create_user(data))

    def _token_pair(self, user: UserIdentity, session: Session, refresh_token: str) -> dict:
        return {
            "access_token": self.tokens.sign(user.pk, session.pk),
            "refresh_token": refresh_token,
            "token_type": "Bearer",
            "expires_in": ACCESS_TOKEN_TTL_SECONDS,
            "refresh_expires_at": session.expires_at,
            "user": {
                "id": user.pk,
                "username": user.username,
                "email": user.email,
                "phone": user.phone,
                "display_name": user.display_name,
            },
        }

    def create_token_pair(self, user: UserIdentity) -> dict:
        refresh_token = self.tokens.new_refresh_token()
        session = self.repository.create_session(
            user.pk,
            token_hash(refresh_token),
            self.clock() + REFRESH_TOKEN_TTL,
        )
        return self._token_pair(user, session, refresh_token)

    def login(self, identifier: str, password: str) -> dict:
        user = self.repository.verify_credentials(identifier, password)
        if user is None:
            raise InvalidCredentialsError("Invalid username or password")
        return self.create_token_pair(user)

    def refresh(self, refresh_token: str) -> dict:
        with self.transaction():
            session = self.repository.lock_session(token_hash(refresh_token))
            if session is None:
                raise InvalidCredentialsError("Refresh token is invalid or expired")
            TokenSession(
                session.pk, session.expires_at, UserAccount(session.user.pk, session.user.is_active)
            ).require_refreshable(self.clock())
            next_token = self.tokens.new_refresh_token()
            self.repository.rotate_session(session.pk, token_hash(next_token))
            return self._token_pair(session.user, session, next_token)

    def logout(self, refresh_token: str) -> None:
        self.repository.revoke_session(token_hash(refresh_token), self.clock())

    def authenticate(self, token: str) -> UserIdentity | None:
        payload = self.tokens.decode(token)
        if payload is None:
            return None
        return self.repository.active_session_user(
            payload.get("session_id"),
            payload.get("user_id"),
            self.clock(),
        )
