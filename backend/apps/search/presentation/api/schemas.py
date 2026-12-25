from ninja import Schema


class PublicSearchTeamOut(Schema):
    """Краткий результат публичного поиска команды."""

    id: int
    name: str
    city: str


class PublicSearchPlayerOut(Schema):
    """Краткий результат публичного поиска игрока."""

    id: int
    full_name: str
    photo_url: str | None


class PublicSearchOut(Schema):
    """Результаты глобального поиска по публичным командам и игрокам."""

    teams: list[PublicSearchTeamOut]
    players: list[PublicSearchPlayerOut]
