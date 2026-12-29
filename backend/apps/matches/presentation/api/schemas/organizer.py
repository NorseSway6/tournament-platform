from datetime import datetime

from ninja import Schema
from pydantic import Field

from apps.matches.presentation.api.schemas.types import (
    MatchResultType,
    MatchStatus,
    TechnicalResultType,
)


class MatchTechnicalResultIn(Schema):
    """Технический результат матча и итоговый счёт."""

    home_score: int = Field(ge=0)
    away_score: int = Field(ge=0)
    result_type: TechnicalResultType


class MatchCloseLiveIn(Schema):
    """Счёт для принудительного завершения зависшего live-матча."""

    home_score: int = Field(ge=0)
    away_score: int = Field(ge=0)


class OrganizerMatchOut(Schema):
    """Представление матча в организаторских операциях."""

    id: int
    tournament_id: int
    stage_id: int
    round_id: int | None
    group_id: int | None
    home_entry_id: int | None
    away_entry_id: int | None
    venue_id: int | None
    scheduled_at: datetime | None
    scheduled_end: datetime | None
    duration_min: int
    status: MatchStatus
    result_type: MatchResultType
    home_score: int | None
    away_score: int | None
    finished_at: datetime | None
