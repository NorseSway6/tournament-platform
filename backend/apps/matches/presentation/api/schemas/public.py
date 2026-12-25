from datetime import date, datetime
from uuid import UUID

from ninja import Schema

from apps.matches.presentation.api.schemas.common import (
    EntrySummary,
    GroupSummary,
    MatchStageSummary,
    RoundSummary,
    TournamentSummary,
    VenueSummary,
)
from apps.matches.presentation.api.schemas.events import MatchEventOut
from apps.matches.presentation.api.schemas.types import (
    LineupPlayerRole,
    MatchResultType,
    MatchStatus,
)
from apps.teams.infrastructure.db.workflows.photos import public_player_photo_url


class MatchOut(Schema):
    """Карточка матча с участниками, турниром, временем и счётом."""

    id: int
    tournament: TournamentSummary
    stage: MatchStageSummary
    round: RoundSummary | None
    group: GroupSummary | None
    home_entry: EntrySummary | None
    away_entry: EntrySummary | None
    venue: VenueSummary | None
    scheduled_at: datetime | None
    scheduled_end: datetime | None
    duration_min: int
    status: MatchStatus
    result_type: MatchResultType
    home_score: int | None
    away_score: int | None
    started_at: datetime | None
    finished_at: datetime | None
    confirmed_at: datetime | None


class MatchDetailOut(MatchOut):
    """Подробная карточка матча с лентой событий."""

    events: list[MatchEventOut]
    home_lineup: list["PublicMatchLineupPlayerOut"]
    away_lineup: list["PublicMatchLineupPlayerOut"]

    @staticmethod
    def resolve_events(match) -> list:
        """Возвращает ленту событий, предзагруженную selector-ом матча"""
        return match.public_events

    @staticmethod
    def resolve_home_lineup(match) -> list:
        """Возвращает местных игроков только принятой заявки, предзагруженной selector-ом."""
        return _public_lineup_players(match, match.home_entry_id)

    @staticmethod
    def resolve_away_lineup(match) -> list:
        """Возвращает приехавших игроков только принятой заявки, предзагруженной selector-ом."""
        return _public_lineup_players(match, match.away_entry_id)


class PublicMatchLineupPlayerOut(Schema):
    """Минимальные публичные данные игрока принятого состава на матч."""

    entry_player_id: int
    player_id: int
    first_name: str
    last_name: str
    middle_name: str
    number: int
    is_starter: bool
    role: LineupPlayerRole
    photo_url: str | None


def _public_lineup_players(match, entry_id: int | None) -> list:
    """Возвращает игроков только принятой заявки, предзагруженной selector-ом."""
    if entry_id is None:
        return []
    lineup = next(
        (item for item in getattr(match, "public_lineups", []) if item.entry_id == entry_id),
        None,
    )
    if lineup is None:
        return []
    return [
        {
            "entry_player_id": slot.entry_player_id,
            "player_id": slot.entry_player.player_id,
            "first_name": slot.entry_player.player.first_name,
            "last_name": slot.entry_player.player.last_name,
            "middle_name": slot.entry_player.player.middle_name,
            "number": slot.number_snapshot,
            "is_starter": slot.is_starter,
            "role": slot.role,
            "photo_url": public_player_photo_url(slot.entry_player.player),
        }
        for slot in lineup.public_players
    ]


class MatchPage(Schema):
    """Страница списка матчей с параметрами пагинации."""

    items: list[MatchOut]
    total: int
    page: int
    page_size: int


class TodayOut(Schema):
    """Матчи на выбранную дату для публичного раздела «Сегодня»."""

    date: date
    timezone: str | None
    items: list[MatchOut]
    total: int


class JudgeMatchesOut(Schema):
    """Матчи текущего судьи за выбранную дату."""

    date: date
    timezone: str | None
    items: list[MatchOut]
    total: int


class MatchLeaseOut(Schema):
    """Токен временной аренды матча и срок её действия."""

    match_id: int
    lease_token: UUID
    expires_at: datetime
    expires_in_seconds: int


class MatchLeaseActionIn(Schema):
    """Токен для операции с арендой матча."""

    lease_token: UUID


class MatchLeaseReleasedOut(Schema):
    """Результат освобождения аренды матча."""

    match_id: int
    released: bool


class MatchConfirmIn(Schema):
    """Данные для подтверждения завершённого матча."""

    lease_token: UUID


class MatchConfirmOut(Schema):
    """Подтверждённый счёт и статус матча."""

    id: int
    status: MatchStatus
    home_score: int
    away_score: int
    confirmed_at: datetime
