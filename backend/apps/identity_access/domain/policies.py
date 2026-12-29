import hashlib
from datetime import timedelta

ACCESS_TOKEN_TTL_SECONDS = 15 * 60
REFRESH_TOKEN_TTL = timedelta(days=30)


class InvalidRegistrationError(ValueError):
    """Данные регистрации нарушают правила учётной записи."""


class InvalidCredentialsError(Exception):
    """Учётные данные или токен недействительны."""


def normalize_registration(data: dict) -> dict:
    email = (data.get("email") or "").strip().lower() or None
    phone = (data.get("phone") or "").strip() or None
    telegram_id = data.get("telegram_id")
    if not (email or phone or telegram_id):
        raise InvalidRegistrationError("At least one of email, phone, or telegram_id is required")
    username = data["username"].strip()
    if not username:
        raise InvalidRegistrationError("username cannot be empty")
    if "@" in username:
        raise InvalidRegistrationError("username cannot contain @")
    return {
        **data,
        "username": username,
        "email": email,
        "phone": phone,
        "telegram_id": telegram_id,
        **{
            field: data.get(field, "").strip()
            for field in ("telegram_username", "display_name", "first_name", "last_name")
        },
    }


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
