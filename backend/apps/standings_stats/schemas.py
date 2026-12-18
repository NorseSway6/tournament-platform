from typing import Literal

from ninja import Schema

ShootoutOutcome = Literal["scored", "saved", "missed", "woodwork"]


class StatisticsPlayerOut(Schema):
    """Краткое описание игрока в ответе статистики."""

    entry_player_id: int
    player_id: int
    name: str
    number: int

    @staticmethod
    def resolve_entry_player_id(entry_player) -> int:
        return entry_player.id

    @staticmethod
    def resolve_name(entry_player) -> str:
        player = entry_player.player
        return " ".join(
            part for part in (player.last_name, player.first_name, player.middle_name) if part
        )


class MatchStatisticsCountersOut(Schema):
    goals: int
    own_goals: int
    assists: int
    shots_total: int
    shots_on_target: int
    shots_off_target: int
    shots_blocked: int
    saves: int
    yellow_cards: int
    red_cards: int
    fouls: int
    offsides: int
    penalties_awarded: int
    penalties_taken: int
    penalties_scored: int
    injuries: int
    corners: int
    direct_free_kicks: int
    indirect_free_kicks: int
    throw_ins: int
    goal_kicks: int
    kickoffs: int
    shootout_attempts: int
    shootout_goals: int


class MatchPlayerStatisticsOut(Schema):
    player: StatisticsPlayerOut
    goals: int
    own_goals: int
    assists: int
    shots_total: int
    shots_on_target: int
    shots_off_target: int
    shots_blocked: int
    saves: int
    yellow_cards: int
    red_cards: int
    fouls: int
    offsides: int
    shootout_attempts: int
    shootout_goals: int


class MatchTeamStatisticsOut(Schema):
    entry_id: int | None
    team_name: str | None
    stats: MatchStatisticsCountersOut
    players: list[MatchPlayerStatisticsOut]


class ShootoutKickOut(Schema):
    event_id: str
    number: int
    entry_id: int
    outcome: ShootoutOutcome
    player: StatisticsPlayerOut | None
    minute: int | None

    @staticmethod
    def resolve_event_id(event) -> str:
        return str(event.id)

    @staticmethod
    def resolve_outcome(event) -> str:
        return event.shot_outcome

    @staticmethod
    def resolve_minute(event) -> int | None:
        return event.minute


class MatchShootoutStatisticsOut(Schema):
    home_score: int
    away_score: int
    kicks: list[ShootoutKickOut]


class MatchStatisticsOut(Schema):
    match_id: int
    home: MatchTeamStatisticsOut
    away: MatchTeamStatisticsOut
    shootout: MatchShootoutStatisticsOut

    @staticmethod
    def resolve_shootout(event) -> dict:
        if isinstance(event, dict):
            return event["shootout"]
        return event.shootout


class ScorerOut(Schema):
    """Бомбардир турнира и его команда."""

    player_id: int
    player_name: str
    team_id: int | None
    team_name: str | None
    goals: int


class ScorersOut(Schema):
    """Список бомбардиров публичного турнира."""

    tournament_id: int
    items: list[ScorerOut]
    total: int
