from datetime import datetime
from uuid import UUID

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q

from apps.common.errors import ConflictError, DomainValidationError
from apps.identity_access.infrastructure.db.models import TokenSession, User


@transaction.atomic
def create_user(data: dict) -> User:
    """Создаёт учетную запись с паролем и хотя бы одним контактным идентификатором."""
    user = User(
        username=data["username"],
        email=data["email"],
        phone=data["phone"],
        telegram_id=data["telegram_id"],
        telegram_username=data["telegram_username"],
        display_name=data["display_name"],
        first_name=data["first_name"],
        last_name=data["last_name"],
    )
    try:
        validate_password(data["password"], user=user)
    except ValidationError as error:
        raise DomainValidationError(
            "Password validation failed",
            validation_error=error,
            validation_location=("body", "password"),
        ) from error

    user.set_password(data["password"])
    try:
        user.full_clean()
    except ValidationError as error:
        error_items = (
            (item for field_errors in error.error_dict.values() for item in field_errors)
            if hasattr(error, "error_dict")
            else iter(error.error_list)
        )
        if any(item.code == "unique" for item in error_items):
            raise ConflictError(
                "One or more user identifiers are already in use",
                code="identifier_taken",
                validation_error=error,
            ) from error
        raise DomainValidationError(
            "User data validation failed", validation_error=error
        ) from error
    try:
        user.save()
    except IntegrityError as error:
        raise ConflictError(
            "Username, email, phone, or telegram_id is already in use", code="identifier_taken"
        ) from error
    return user


class DjangoAuthRepository:
    def create_user(self, data: dict) -> User:
        return create_user(data)

    def verify_credentials(self, identifier: str, password: str) -> User | None:
        user = User.objects.filter(
            Q(username__iexact=identifier) | Q(email__iexact=identifier) | Q(phone=identifier)
        ).first()
        if user is None or not user.is_active or not user.check_password(password):
            return None
        return user

    def create_session(self, user_id: int, token_hash: str, expires_at: datetime):
        return TokenSession.objects.create(
            user_id=user_id, refresh_token_hash=token_hash, expires_at=expires_at
        )

    def lock_session(self, token_hash: str):
        return (
            TokenSession.objects.select_for_update()
            .select_related("user")
            .filter(refresh_token_hash=token_hash, revoked_at__isnull=True)
            .first()
        )

    def rotate_session(self, session_id: UUID, token_hash: str) -> None:
        TokenSession.objects.filter(pk=session_id).update(refresh_token_hash=token_hash)

    def revoke_session(self, token_hash: str, now: datetime) -> None:
        TokenSession.objects.filter(refresh_token_hash=token_hash, revoked_at__isnull=True).update(
            revoked_at=now
        )

    def active_session_user(self, session_id: str, user_id: int, now: datetime) -> User | None:
        session = (
            TokenSession.objects.select_related("user")
            .filter(
                pk=session_id,
                user_id=user_id,
                revoked_at__isnull=True,
                expires_at__gt=now,
                user__is_active=True,
            )
            .first()
        )
        return session.user if session is not None else None
