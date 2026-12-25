from ninja import Schema

from apps.teams.schemas.types import (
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

    @staticmethod
    def resolve_name(user) -> str:
        """Извлекает публичное отображаемое имя капитана."""
        return user.display_name or user.get_full_name() or user.username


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

    @staticmethod
    def resolve_id(entry_player) -> int:
        return entry_player.player_id

    @staticmethod
    def resolve_first_name(entry_player) -> str:
        return entry_player.player.first_name

    @staticmethod
    def resolve_last_name(entry_player) -> str:
        return entry_player.player.last_name

    @staticmethod
    def resolve_middle_name(entry_player) -> str:
        return entry_player.player.middle_name

    @staticmethod
    def resolve_number(entry_player) -> int:
        return entry_player.number

    @staticmethod
    def resolve_photo_url(entry_player) -> str | None:
        from apps.teams.services.photos import public_player_photo_url

        return public_player_photo_url(entry_player.player)


class TeamTournamentMembership(TournamentMembership):
    """Турнир и статус заявки команды на участие в нём."""

    entry_status: TournamentEntryStatus
    players: list[PublicRosterPlayerOut]

    @staticmethod
    def resolve_id(entry) -> int:
        """Берёт ID турнира из заявки команды."""
        return entry.tournament_id

    @staticmethod
    def resolve_slug(entry) -> str:
        """Берёт slug турнира из заявки команды."""
        return entry.tournament.slug

    @staticmethod
    def resolve_name(entry) -> str:
        """Берёт название турнира из заявки команды."""
        return entry.tournament.name

    @staticmethod
    def resolve_status(entry) -> str:
        """Возвращает статус турнира, не подменяя его статусом заявки."""
        return entry.tournament.status

    @staticmethod
    def resolve_entry_status(entry) -> str:
        """Возвращает статус заявки команды на турнир."""
        return entry.status

    @staticmethod
    def resolve_players(entry) -> list:
        """Возвращает активный ростер из публичного selector-а."""
        return entry.public_players


class TeamOut(Schema):
    """Публичная карточка команды с капитаном и турнирами."""

    id: int
    name: str
    city: str
    captain: CaptainSummary
    tournaments: list[TeamTournamentMembership]

    @staticmethod
    def resolve_tournaments(team) -> list:
        """Использует отфильтрованные публичные заявки из selector."""
        return team.public_entries


class PlayerEntryOut(Schema):
    """Участие игрока в составе команды и турнира."""

    entry_id: int
    number: int
    status: EntryPlayerStatus
    team: PersonSummary
    tournament: TournamentMembership

    @staticmethod
    def resolve_team(membership):
        """Возвращает команду, связанную с заявкой игрока."""
        return membership.entry.team

    @staticmethod
    def resolve_tournament(membership):
        """Возвращает турнир, связанный с заявкой игрока."""
        return membership.entry.tournament


class PlayerOut(Schema):
    """Публичная карточка игрока и его активных заявок."""

    id: int
    first_name: str
    last_name: str
    middle_name: str
    full_name: str
    photo_url: str | None
    entries: list[PlayerEntryOut]

    @staticmethod
    def resolve_full_name(player) -> str:
        """Собирает полное имя из публичных полей профиля игрока."""
        return " ".join(
            part for part in (player.last_name, player.first_name, player.middle_name) if part
        )

    @staticmethod
    def resolve_photo_url(player) -> str | None:
        from apps.teams.services.photos import public_player_photo_url

        return public_player_photo_url(player)

    @staticmethod
    def resolve_entries(player) -> list:
        """Возвращает только публичные активные составы игрока."""
        return player.public_memberships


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

    @staticmethod
    def resolve_full_name(player) -> str:
        return " ".join(
            part for part in (player.last_name, player.first_name, player.middle_name) if part
        )

    @staticmethod
    def resolve_photo_url(player) -> str | None:
        from apps.teams.services.photos import public_player_photo_url

        return public_player_photo_url(player)


class PublicSearchOut(Schema):
    """Результаты глобального поиска по публичным командам и игрокам."""

    teams: list[PublicSearchTeamOut]
    players: list[PublicSearchPlayerOut]
