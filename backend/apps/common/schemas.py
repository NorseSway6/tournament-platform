from ninja import Schema


class PhotoUrlOut(Schema):
    """Ссылка на текущую фотографию после изменения."""

    photo_url: str | None
