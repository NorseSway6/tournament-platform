from apps.media_assets.infrastructure.adapters.images import signed_image_url
from apps.media_assets.infrastructure.adapters.photos import DjangoPhotoTarget
from apps.registrations.models import EntryPlayer
from apps.teams.application.photos import PlayerPhotoContext
from apps.teams.domain.entities import Player as DomainPlayer
from apps.teams.models import Player


def linked_player_photo(user_id: int) -> DjangoPhotoTarget | None:
    player = Player.objects.filter(user_id=user_id).first()
    return DjangoPhotoTarget(player, "photo") if player else None


def public_player_photo_url(player: Player) -> str | None:
    return signed_image_url(player.photo)


def captain_photo_target(
    captain_id: int, entry_id: int, entry_player_id: int
) -> PlayerPhotoContext | None:
    row = (
        EntryPlayer.objects.select_related("player", "entry__team")
        .filter(pk=entry_player_id, entry_id=entry_id, entry__team__captain_id=captain_id)
        .first()
    )
    if row is None:
        return None
    return PlayerPhotoContext(
        DomainPlayer(row.player_id, row.player.user_id), DjangoPhotoTarget(row.player, "photo")
    )
