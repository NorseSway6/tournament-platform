def is_platform_admin(user) -> bool:
    """Проверяет глобальное административное полномочие."""
    return bool(user and (user.is_superuser or user.is_platform_admin))
