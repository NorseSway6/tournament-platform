from ninja import Schema

from apps.teams.presentation.api.schemas.types import (
    EntryPlayerStatus,
    TournamentEntryStatus,
    TournamentStatus,
)


class PersonSummary(Schema):
    """Минимальные идентификатор и имя публичного участника."""

    id: int
    name: str


class CaptainSummary(Schema):
    """Публичное имя капитана команды."""

    id: int
    name: str


class TournamentMembership(Schema):
    """Краткие сведения о турнире, в котором участвует сущность."""

    id: int
    slug: str
    name: str
    status: TournamentStatus


class PublicRosterPlayerOut(Schema):
    """Публичное имя и игровой номер игрока турнирного ростера."""

    id: int
    first_name: str
    last_name: str
    middle_name: str
    number: int
    photo_url: str | None


class TeamTournamentMembership(TournamentMembership):
    """Турнир и статус заявки команды на участие в нём."""

    entry_status: TournamentEntryStatus
    players: list[PublicRosterPlayerOut]


class TeamOut(Schema):
    """Публичная карточка команды с капитаном и турнирами."""

    id: int
    name: str
    city: str
    captain: CaptainSummary
    tournaments: list[TeamTournamentMembership]


class PlayerEntryOut(Schema):
    """Участие игрока в составе команды и турнира."""

    entry_id: int
    number: int
    status: EntryPlayerStatus
    team: PersonSummary
    tournament: TournamentMembership


class PlayerOut(Schema):
    """Публичная карточка игрока и его активных заявок."""

    id: int
    first_name: str
    last_name: str
    middle_name: str
    full_name: str
    photo_url: str | None
    entries: list[PlayerEntryOut]
