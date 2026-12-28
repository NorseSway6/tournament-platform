from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from apps.common.errors import DomainValidationError
from apps.matches.domain.enums import (
    EventType,
    GoalKind,
    Period,
    RestartKind,
    ShootoutOutcome,
    ShotOutcome,
)


@dataclass(frozen=True)
class EventReference:
    id: UUID
    type: str
    derived_from_event_id: UUID | None


@dataclass(frozen=True)
class EventValidationContext:
    participant_ids: set[int]
    player_entries: dict[int, int]
    eligible_players: set[tuple[int, int]]
    active_penalty_award: bool = False
    penalty_has_shot: bool = False
    shootout_number_used: bool = False
    target: EventReference | None = None


class EventValidator(Protocol):
    def validate_play(self, context: EventValidationContext, event_data: dict) -> None: ...
    def validate_revision(self, context: EventValidationContext, event_data: dict) -> None: ...


# События, которые должны быть привязаны к конкретному игроку заявки.
PLAYER_REQUIRED_EVENT_TYPES = frozenset(
    {
        EventType.OWN_GOAL,
        EventType.YELLOW,
        EventType.RED,
        EventType.SUBSTITUTION,
    }
)
EVENTS_REQUIRING_ENTRY = frozenset(
    {
        EventType.SHOT,
        EventType.OWN_GOAL,
        EventType.PENALTY_AWARDED,
        EventType.SHOOTOUT_KICK,
        EventType.FOUL,
        EventType.OFFSIDE,
        EventType.RESTART,
        EventType.INJURY,
        EventType.YELLOW,
        EventType.RED,
        EventType.SUBSTITUTION,
    }
)
TIMED_EVENT_TYPES = EVENTS_REQUIRING_ENTRY


def validate_player_event_fields(
    event_type: str, entry_id: int | None, player_id: int | None
) -> None:
    """Требует команду и игрока для событий, которые относятся к конкретному футболисту."""
    if event_type not in PLAYER_REQUIRED_EVENT_TYPES:
        return
    if entry_id is None:
        raise DomainValidationError("This event type requires entry_id")
    if player_id is None:
        raise DomainValidationError("This event type requires entry_player_id")


class MatchEventValidator:
    def validate_play(self, context: EventValidationContext, event_data: dict) -> None:
        entry_id = event_data["entry_id"]
        player_id = event_data["entry_player_id"]
        related_player_id = event_data.get("related_entry_player_id")
        event_type = event_data["type"]
        assistant_id = event_data.get("assistant_entry_player_id")
        goalkeeper_id = event_data.get("goalkeeper_entry_player_id")
        linked_event_id = event_data.get("linked_event_id")
        shot_outcome = event_data.get("shot_outcome")
        goal_kind = event_data.get("goal_kind")
        restart_kind = event_data.get("restart_kind")
        shootout_number = event_data.get("shootout_number")
        participant_ids = context.participant_ids

        if entry_id is not None and entry_id not in participant_ids:
            raise DomainValidationError("Event entry must be one of the match participants")
        validate_player_event_fields(event_type, entry_id, player_id)
        if event_type in EVENTS_REQUIRING_ENTRY and entry_id is None:
            raise DomainValidationError("This event type requires entry_id")
        if event_type in TIMED_EVENT_TYPES and event_data.get("period") is None:
            raise DomainValidationError("This event type requires period")
        if player_id is not None and (
            entry_id is None or context.player_entries.get(player_id) != entry_id
        ):
            raise DomainValidationError("entry_player_id must belong to entry_id")
        if related_player_id is not None and (
            entry_id is None or context.player_entries.get(related_player_id) != entry_id
        ):
            raise DomainValidationError("related_entry_player_id must belong to entry_id")
        if event_type == EventType.SUBSTITUTION:
            if player_id is None or related_player_id is None:
                raise DomainValidationError("Substitution events require both player IDs")
            if player_id == related_player_id:
                raise DomainValidationError("A substitution requires two different players")
        elif related_player_id is not None:
            raise DomainValidationError("related_entry_player_id is only valid for substitution")

        if assistant_id is not None and (
            assistant_id not in context.player_entries
            or context.player_entries[assistant_id] != entry_id
        ):
            raise DomainValidationError("assistant_entry_player_id must belong to entry_id")
        if goalkeeper_id is not None:
            opponent_ids = participant_ids - {entry_id}
            if context.player_entries.get(goalkeeper_id) not in opponent_ids:
                raise DomainValidationError(
                    "goalkeeper_entry_player_id must belong to the opposing team"
                )

        player_references = [
            (entry_id, player_id),
            (entry_id, related_player_id),
            (entry_id, assistant_id),
        ]
        if goalkeeper_id is not None:
            opponent_entry_id = next(iter(participant_ids - {entry_id}), None)
            player_references.append((opponent_entry_id, goalkeeper_id))
        if any(
            referenced_player_id is not None
            and referenced_entry_id is not None
            and (referenced_entry_id, referenced_player_id) not in context.eligible_players
            for referenced_entry_id, referenced_player_id in player_references
        ):
            raise DomainValidationError(
                "Player must be included in the match lineup or active roster"
            )

        if event_type == EventType.SHOT:
            if shot_outcome not in tuple(ShotOutcome):
                raise DomainValidationError("shot_outcome is required for shot events")
            if event_data.get("period") == Period.PENALTIES:
                raise DomainValidationError("Use shootout_kick for penalty shoot-out attempts")
            if shot_outcome == ShotOutcome.GOAL:
                if player_id is None or goal_kind is None:
                    raise DomainValidationError("A goal requires entry_player_id and goal_kind")
            elif goal_kind is not None:
                raise DomainValidationError("goal_kind is only valid when shot_outcome is goal")
            if assistant_id is not None:
                if goal_kind not in (
                    GoalKind.OPEN_PLAY,
                    GoalKind.OTHER_SET_PIECE,
                ):
                    raise DomainValidationError(
                        "An assistant is only valid for open-play or set-piece goals"
                    )
                if assistant_id == player_id:
                    raise DomainValidationError("The scorer cannot be their own assistant")
            if goalkeeper_id is not None and shot_outcome != ShotOutcome.SAVED:
                raise DomainValidationError(
                    "goalkeeper_entry_player_id is only valid for saved shots"
                )
            if goal_kind == GoalKind.PENALTY and linked_event_id is None:
                raise DomainValidationError(
                    "A penalty goal must reference its penalty_awarded event"
                )
            if (
                linked_event_id is not None
                and shot_outcome == ShotOutcome.GOAL
                and goal_kind != GoalKind.PENALTY
            ):
                raise DomainValidationError(
                    "A shot linked to a penalty award must have goal_kind=penalty"
                )
            if linked_event_id is not None:
                if not context.active_penalty_award:
                    raise DomainValidationError(
                        "linked_event_id must reference an active penalty award for this team"
                    )
                if context.penalty_has_shot:
                    raise DomainValidationError("A penalty award can have only one active shot")
        elif event_type != EventType.SHOOTOUT_KICK and any(
            value is not None for value in (shot_outcome, goal_kind, assistant_id, goalkeeper_id)
        ):
            raise DomainValidationError("Shot fields are only valid for shot events")

        if event_type == EventType.OWN_GOAL and event_data.get("period") == Period.PENALTIES:
            raise DomainValidationError("Own goals cannot be recorded during a penalty shoot-out")
        if event_type == EventType.SHOOTOUT_KICK:
            if event_data.get("period") != Period.PENALTIES:
                raise DomainValidationError("Shoot-out kicks require the penalties period")
            if shot_outcome not in tuple(ShootoutOutcome) or shootout_number is None:
                raise DomainValidationError(
                    "Shoot-out kicks require an outcome and shootout_number"
                )
            if any(
                value is not None
                for value in (goal_kind, assistant_id, goalkeeper_id, linked_event_id)
            ):
                raise DomainValidationError("Regular shot fields are not valid for shoot-out kicks")
            if context.shootout_number_used:
                raise DomainValidationError("shootout_number must be unique within the match")
        elif shootout_number is not None:
            raise DomainValidationError("shootout_number is only valid for shootout_kick events")
        if event_type == EventType.RESTART:
            if restart_kind not in tuple(RestartKind):
                raise DomainValidationError("restart_kind is required for restart events")
        elif restart_kind is not None:
            raise DomainValidationError("restart_kind is only valid for restart events")
        if linked_event_id is not None and event_type != EventType.SHOT:
            raise DomainValidationError("linked_event_id is only valid for shot events")

    def validate_revision(self, context: EventValidationContext, event_data: dict) -> None:
        event_type = event_data["type"]
        target_event_id = event_data.get("target_event_id")
        if event_type in (EventType.VOID, EventType.REVIEW_OK):
            if target_event_id is None:
                raise DomainValidationError("Revision events require target_event_id")
            target = context.target
            if target is None or target.type in (EventType.VOID, EventType.REVIEW_OK):
                raise DomainValidationError(
                    "target_event_id must reference a base event in this match"
                )
            if target.derived_from_event_id is not None:
                raise DomainValidationError(
                    "A generated dismissal can only be cancelled by correcting its caution"
                )
            return
        if target_event_id is not None:
            raise DomainValidationError("target_event_id is only valid for revision events")
