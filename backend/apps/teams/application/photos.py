from dataclasses import dataclass
from typing import BinaryIO, Protocol

from apps.common.errors import NotFoundError
from apps.media_assets.application.public import ImageProcessor, PhotoTarget, replace_photo
from apps.teams.domain.entities import Player


@dataclass(frozen=True)
class PlayerPhotoContext:
    player: Player
    target: PhotoTarget


class CaptainPhotoReader(Protocol):
    def __call__(
        self, captain_id: int, entry_id: int, entry_player_id: int
    ) -> PlayerPhotoContext | None: ...


class CaptainPlayerPhotos:
    def __init__(self, reader: CaptainPhotoReader, normalize: ImageProcessor):
        self.reader = reader
        self.normalize = normalize

    def update(
        self, captain_id: int, entry_id: int, entry_player_id: int, upload: BinaryIO | None
    ) -> str | None:
        context = self.reader(captain_id, entry_id, entry_player_id)
        if context is None:
            raise NotFoundError("Entry player not found")
        context.player.require_captain_photo_editable()
        return replace_photo(context.target, upload, self.normalize)
