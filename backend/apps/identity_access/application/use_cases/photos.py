from collections.abc import Callable
from typing import BinaryIO

from apps.media_assets.application.public import ImageProcessor, PhotoTarget, replace_photo


class ProfilePhotoUseCase:
    def __init__(
        self,
        player_target: Callable[[int], PhotoTarget | None],
        avatar_target: Callable[[int], PhotoTarget],
        normalize: ImageProcessor,
    ):
        self.player_target = player_target
        self.avatar_target = avatar_target
        self.normalize = normalize

    def set_photo(self, user_id: int, upload: BinaryIO | None) -> str | None:
        target = self.player_target(user_id)
        if target is None:
            target = self.avatar_target(user_id)
        return replace_photo(target, upload, self.normalize)
