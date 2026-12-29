from django.http import HttpRequest
from ninja import File, Router, Status, UploadedFile
from ninja.errors import HttpError

from apps.common.api_errors import api_response
from apps.common.errors import DomainValidationError, UnauthorizedError
from apps.identity_access.domain.policies import InvalidCredentialsError, InvalidRegistrationError
from apps.identity_access.presentation.api.dependencies import (
    access_token_auth,
    request_user_id,
)
from apps.identity_access.presentation.api.schemas.auth import (
    AuthLoginIn,
    AuthRegisterIn,
    AuthTokenPairOut,
    RefreshTokenIn,
)
from apps.identity_access.presentation.api.schemas.profile import MeOut, ProfilePhotoOut
from bootstrap.container import auth_use_cases, profile_use_cases

router = Router(tags=["Identity"])


@router.post(
    "/auth/register",
    response=api_response({201: AuthTokenPairOut}),
    operation_id="apps_identity_access_api_routes_register_user",
)
def register_user(request: HttpRequest, payload: AuthRegisterIn):
    """Создаёт обычную учетную запись и сразу выдаёт пару токенов."""
    try:
        return Status(201, auth_use_cases.register(payload.model_dump()))
    except InvalidRegistrationError as error:
        raise DomainValidationError(str(error)) from error


@router.post(
    "/auth/login",
    response=api_response(AuthTokenPairOut),
    operation_id="apps_identity_access_api_routes_login",
)
def login(request: HttpRequest, payload: AuthLoginIn):
    """Проверяет логин или контакт и выдаёт access/refresh токены."""
    try:
        return auth_use_cases.login(payload.identifier, payload.password)
    except InvalidCredentialsError as error:
        raise UnauthorizedError(str(error)) from error


@router.post(
    "/auth/refresh",
    response=api_response(AuthTokenPairOut),
    operation_id="apps_identity_access_api_routes_refresh",
)
def refresh(request: HttpRequest, payload: RefreshTokenIn):
    """Ротирует refresh-токен и выпускает новую пару токенов."""
    try:
        return auth_use_cases.refresh(payload.refresh_token)
    except InvalidCredentialsError as error:
        raise UnauthorizedError(str(error)) from error


@router.post(
    "/auth/logout",
    response=api_response({204: None}),
    operation_id="apps_identity_access_api_routes_logout",
)
def logout(request: HttpRequest, payload: RefreshTokenIn):
    """Отзывает refresh-сессию и все выпущенные для неё access-токены."""
    auth_use_cases.logout(payload.refresh_token)
    return Status(204, None)


@router.get(
    "/me",
    response=api_response(MeOut),
    auth=access_token_auth,
    operation_id="apps_identity_access_api_routes_get_me",
)
def get_me(request: HttpRequest):
    """Возвращает профиль и контексты ролей владельца access-токена."""
    return profile_use_cases.get_me(request_user_id(request))


@router.put(
    "/me/avatar",
    response=api_response(ProfilePhotoOut),
    auth=access_token_auth,
    operation_id="apps_identity_access_api_routes_put_profile_photo",
)
def put_profile_photo(request: HttpRequest, file: UploadedFile = File(...)):
    """Загружает фото текущего аккаунта или связанного с ним игрока."""
    try:
        photo_url = profile_use_cases.set_photo(request_user_id(request), file)
    except ValueError as error:
        raise HttpError(400, str(error)) from error
    return {"photo_url": photo_url}


@router.delete(
    "/me/avatar",
    response=api_response({204: None}),
    auth=access_token_auth,
    operation_id="apps_identity_access_api_routes_delete_profile_photo",
)
def delete_profile_photo(request: HttpRequest):
    """Удаляет фото текущего аккаунта или связанного с ним игрока."""
    profile_use_cases.set_photo(request_user_id(request), None)
    return Status(204, None)
