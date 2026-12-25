from uuid import uuid4

from django.conf import settings
from django.db import models


def player_photo_upload_to(instance, filename: str) -> str:
    """Сохраняет фото игрока под непредсказуемым именем."""
    suffix = filename.rsplit(".", 1)[-1].lower()
    return f"avatars/players/{uuid4().hex}.{suffix}"


class Player(models.Model):
    last_name = models.CharField(max_length=100)
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    photo = models.ImageField(upload_to=player_photo_upload_to, null=True, blank=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="player_profile",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_players",
    )

    class Meta:
        indexes = [models.Index(fields=["last_name", "first_name"], name="teams_player_name_idx")]

    def __str__(self) -> str:
        """Возвращает ФИО игрока для админки и журналов."""
        return " ".join(
            part for part in (self.last_name, self.first_name, self.middle_name) if part
        )
