from django.core.files.uploadedfile import UploadedFile

from apps.common.errors import NotFoundError
from apps.common.images import normalize_avatar, signed_image_url
from apps.teams.models import EntryPlayer, Player


def _replace_photo(instance, field_name: str, upload: UploadedFile | None) -> str | None:
    """Заменяет или удаляет файл, сохраняя новую ссылку до удаления старого объекта."""
    image_field = getattr(instance, field_name)
    old_name = image_field.name
    if upload is None:
        if not old_name:
            return None
        image_field.name = ""
        instance.save(update_fields=[field_name])
        image_field.storage.delete(old_name)
        return None

    content, extension = normalize_avatar(upload)
    try:
        image_field.save(f"avatar.{extension}", content, save=False)
        new_name = image_field.name
        instance.save(update_fields=[field_name])
    except Exception:
        if image_field.name and image_field.name != old_name:
            image_field.storage.delete(image_field.name)
        image_field.name = old_name
        raise

    if old_name and old_name != new_name:
        image_field.storage.delete(old_name)
    return signed_image_url(image_field)


def set_user_profile_photo(user, upload: UploadedFile | None) -> str | None:
    """Меняет фото аккаунта или связанного с ним игрока."""
    try:
        player = Player.objects.get(user_id=user.pk)
    except Player.DoesNotExist:
        user = type(user).objects.get(pk=user.pk)
        return _replace_photo(user, "avatar", upload)
    return _replace_photo(player, "photo", upload)


def public_player_photo_url(player: Player) -> str | None:
    """Возвращает подписанную ссылку на публичное фото игрока."""
    return signed_image_url(player.photo)


def update_captain_player_photo(
    captain_id: int,
    entry_id: int,
    entry_player_id: int,
    upload: UploadedFile | None,
) -> str | None:
    """Меняет фото игрока в заявке капитана, только если у игрока нет аккаунта."""
    entry_player = (
        EntryPlayer.objects.select_related("player", "entry__team")
        .filter(pk=entry_player_id, entry_id=entry_id, entry__team__captain_id=captain_id)
        .first()
    )
    if entry_player is None:
        raise NotFoundError("Entry player not found")
    if entry_player.player.user_id is not None:
        raise PermissionError("A player with a linked account manages their own photo")
    return _replace_photo(entry_player.player, "photo", upload)
