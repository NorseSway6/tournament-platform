from ninja import Schema
from pydantic import Field

from apps.teams.presentation.api.schemas.common import CaptainSummary


class CaptainTeamCreateIn(Schema):
    """Данные для создания команды капитаном."""

    name: str = Field(min_length=1, max_length=150)
    city: str = Field(default="", max_length=100)


class CaptainTeamPatchIn(Schema):
    """Частично изменяемые капитаном название и город команды."""

    name: str | None = Field(default=None, min_length=1, max_length=150)
    city: str | None = Field(default=None, max_length=100)


class CaptainTransferIn(Schema):
    """Новый капитан команды, выбранный по username или email."""

    identifier: str = Field(min_length=1, max_length=254)


class TeamCaptainOut(Schema):
    """Команда после передачи капитанства."""

    id: int
    name: str
    city: str
    captain: CaptainSummary


class CaptainTeamOut(Schema):
    """Краткий ответ после создания или изменения команды."""

    id: int
    name: str
    city: str


class CaptainTeamsOut(Schema):
    """Список команд капитана и их общее количество."""

    items: list[CaptainTeamOut]
    total: int
