from enum import StrEnum


class MatchStatus(StrEnum):
    SCHEDULED = "scheduled"
    LINEUPS_OPEN = "lineups_open"
    LIVE = "live"
    FINISHED = "finished"
    CONFIRMED = "confirmed"
    POSTPONED = "postponed"
    CANCELLED = "cancelled"
    TECHNICAL = "technical"


class ResultType(StrEnum):
    PLAYED = "played"
    TECH_WIN_HOME = "tech_win_home"
    TECH_WIN_AWAY = "tech_win_away"
    WALKOVER = "walkover"


class Period(StrEnum):
    FIRST_HALF = "first_half"
    HALF_TIME = "half_time"
    SECOND_HALF = "second_half"
    EXTRA_TIME_FIRST = "extra_time_first"
    EXTRA_TIME_SECOND = "extra_time_second"
    PENALTIES = "penalties"


class EventSource(StrEnum):
    JUDGE = "judge"
    ORGANIZER = "organizer"
    SYSTEM = "system"


class EventType(StrEnum):
    SHOT = "shot"
    OWN_GOAL = "own_goal"
    PENALTY_AWARDED = "penalty_awarded"
    SHOOTOUT_KICK = "shootout_kick"
    FOUL = "foul"
    OFFSIDE = "offside"
    RESTART = "restart"
    INJURY = "injury"
    YELLOW = "yellow"
    RED = "red"
    SUBSTITUTION = "sub"
    PERIOD_START = "period_start"
    PERIOD_END = "period_end"
    PAUSE = "pause"
    RESUME = "resume"
    FINISH = "finish"
    VOID = "void"
    REVIEW_OK = "review_ok"
    NOTE = "note"


class ShotOutcome(StrEnum):
    GOAL = "goal"
    SAVED = "saved"
    BLOCKED = "blocked"
    OFF_TARGET = "off_target"
    WOODWORK = "woodwork"


class GoalKind(StrEnum):
    OPEN_PLAY = "open_play"
    PENALTY = "penalty"
    DIRECT_FREE_KICK = "direct_free_kick"
    OTHER_SET_PIECE = "other_set_piece"


class RestartKind(StrEnum):
    CORNER = "corner"
    DIRECT_FREE_KICK = "direct_free_kick"
    INDIRECT_FREE_KICK = "indirect_free_kick"
    THROW_IN = "throw_in"
    GOAL_KICK = "goal_kick"
    KICKOFF = "kickoff"


class ShootoutOutcome(StrEnum):
    SCORED = "scored"
    SAVED = "saved"
    MISSED = "missed"
    WOODWORK = "woodwork"
