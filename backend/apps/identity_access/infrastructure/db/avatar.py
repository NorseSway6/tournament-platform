from uuid import uuid4


def user_avatar_upload_to(instance, filename: str) -> str:
    """Сохраняет аватары под непредсказуемыми именами без исходных имён файлов."""
    suffix = filename.rsplit(".", 1)[-1].lower()
    return f"avatars/users/{uuid4().hex}.{suffix}"
