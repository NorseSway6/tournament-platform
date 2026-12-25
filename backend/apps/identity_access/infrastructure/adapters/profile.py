from typing import BinaryIO

from apps.identity_access.application.dto import Profile
from apps.identity_access.infrastructure.db.models import User


class DjangoProfileAdapter:
    def profile(self, user_id: int) -> Profile:
        from apps.teams.infrastructure.db.workflows.photos import public_player_photo_url

        user = User.objects.select_related("player_profile").get(pk=user_id)
        if hasattr(user, "player_profile"):
            avatar_url = public_player_photo_url(user.player_profile)
        else:
            avatar_url = user.avatar.url if user.avatar else None
        return Profile(
            id=user.pk,
            username=user.username,
            display_name=user.display_name or user.get_full_name() or user.username,
            first_name=user.first_name,
            last_name=user.last_name,
            avatar_url=avatar_url,
            is_admin=user.is_superuser or user.is_platform_admin,
        )

    def set_photo(self, user_id: int, upload: BinaryIO | None) -> str | None:
        from apps.teams.infrastructure.db.workflows.photos import set_user_profile_photo

        return set_user_profile_photo(User.objects.get(pk=user_id), upload)
