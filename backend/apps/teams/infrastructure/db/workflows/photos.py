from django.core.files.uploadedfile import UploadedFile

from apps.common.errors import NotFoundError
from apps.media_assets.infrastructure.adapters.images import signed_image_url
from apps.media_assets.infrastructure.adapters.photos import (
    _replace_photo as _replace_photo,
)
from apps.registrations.models import EntryPlayer
from apps.teams.infrastructure.db.models import Player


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
