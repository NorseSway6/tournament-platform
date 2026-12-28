from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class MatchRelations:
    tournament_id: int | None
    stage_id: int | None
    stage_tournament_id: int | None
    round_stage_id: int | None
    group_stage_id: int | None
    stage_kind: str | None
    home_entry_id: int | None
    home_tournament_id: int | None
    away_entry_id: int | None
    away_tournament_id: int | None
    has_round: bool
    has_group: bool

    def errors(self) -> dict[str, str]:
        errors = {}
        if self.stage_id and self.tournament_id and self.stage_tournament_id != self.tournament_id:
            errors["stage"] = "Stage must belong to the selected tournament."
        if self.has_round and self.stage_id and self.round_stage_id != self.stage_id:
            errors["round"] = "Round must belong to the selected stage."
        if self.has_group and self.stage_id and self.group_stage_id != self.stage_id:
            errors["group"] = "Group must belong to the selected stage."
        if self.has_group and self.stage_id and self.stage_kind != "groups":
            errors["group"] = "A match can only use a group in a groups stage."
        for field, entry_id, tournament_id in (
            ("home_entry", self.home_entry_id, self.home_tournament_id),
            ("away_entry", self.away_entry_id, self.away_tournament_id),
        ):
            if entry_id and self.tournament_id and tournament_id != self.tournament_id:
                errors[field] = "Team entry must belong to the selected tournament."
        if self.home_entry_id and self.home_entry_id == self.away_entry_id:
            errors["away_entry"] = "Home and away entries must be different."
        return errors


def event_relation_error(
    *,
    match_id: int | None,
    target_match_id: int | None,
    source_match_id: int | None,
    source_id: UUID | None,
    event_id: UUID | None,
    entry_id: int | None,
    entry_tournament_id: int | None,
    match_tournament_id: int | None,
    player_entry_id: int | None,
    related_entry_id: int | None,
    assistant_entry_id: int | None,
    goalkeeper_entry_id: int | None,
    participants: set[int | None],
    linked_match_id: int | None,
) -> dict[str, str] | None:
    if target_match_id is not None and match_id and target_match_id != match_id:
        return {"target_event": "Target event must belong to the same match."}
    if source_match_id is not None and match_id and source_match_id != match_id:
        return {"derived_from_event": "Source event must belong to the same match."}
    if source_id == event_id and event_id is not None:
        return {"derived_from_event": "An event cannot derive from itself."}
    if entry_id and match_id and entry_tournament_id != match_tournament_id:
        return {"entry": "Entry must belong to the match tournament."}
    if player_entry_id is not None and entry_id and player_entry_id != entry_id:
        return {"player": "Player must belong to the selected entry."}
    if related_entry_id is not None and entry_id and related_entry_id != entry_id:
        return {"related_player": "Related player must belong to the selected entry."}
    if assistant_entry_id is not None and entry_id and assistant_entry_id != entry_id:
        return {"assistant": "Assistant must belong to the selected entry."}
    if (
        goalkeeper_entry_id is not None
        and match_id
        and goalkeeper_entry_id not in participants - {entry_id}
    ):
        return {"goalkeeper": "Goalkeeper must belong to the opposing team."}
    if linked_match_id is not None and match_id and linked_match_id != match_id:
        return {"linked_event": "Linked event must belong to the same match."}
    return None
