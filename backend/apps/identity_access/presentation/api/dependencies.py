from collections.abc import Callable
from typing import Any

from django.http import HttpRequest
from ninja.errors import HttpError
from ninja.security import HttpBearer

from apps.identity_access.application.actor import ActorContext
from apps.identity_access.domain.access import is_platform_admin
from bootstrap.container import auth_use_cases


class AccessTokenAuth(HttpBearer):
    """Выполняет проверку bearer token с возможностью дополнительной проверки доменных прав доступа."""

    def __init__(
        self,
        permission_check: Callable[[HttpRequest, Any], bool] | None = None,
        forbidden_message: str = "Access to this resource is forbidden",
    ) -> None:
        self.permission_check = permission_check
        self.forbidden_message = forbidden_message
        super().__init__()

    def authenticate(self, request: HttpRequest, token: str):
        user = auth_use_cases.authenticate(token)
        if user is None:
            return None
        if self.permission_check and not self.permission_check(request, user):
            raise HttpError(403, self.forbidden_message)
        return user


access_token_auth = AccessTokenAuth()


def request_user_id(request: HttpRequest) -> int:
    """Возвращает идентификатор аутентифицированного пользователя, полученный посредством bearer-аутентификации."""
    user = getattr(request, "auth", None)
    if user is None or not getattr(user, "is_authenticated", False):
        raise HttpError(401, "A valid Bearer access token is required")
    return user.pk


def optional_access_token_user(request: HttpRequest):
    """Возвращает пользователя по bearer-токену, если он передан и действителен."""
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    return auth_use_cases.authenticate(token)


def actor_context(request: HttpRequest) -> ActorContext:
    return ActorContext(request_user_id(request), is_platform_admin(request.auth))
