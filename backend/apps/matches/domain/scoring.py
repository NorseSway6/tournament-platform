from typing import Protocol


class ScoreCalculator(Protocol):
    def __call__(
        self, home_entry_id: int | None, away_entry_id: int | None, events: list[dict]
    ) -> tuple[int, int]: ...


def score_events(
    home_entry_id: int | None, away_entry_id: int | None, events: list[dict]
) -> tuple[int, int]:
    """Рассчитывает счёт без обращения к базе данных."""
    voided_ids = {
        event["target_event_id"]
        for event in events
        if event["type"] == "void" and event["target_event_id"] is not None
    }
    scores = {home_entry_id: 0, away_entry_id: 0}
    for event in events:
        if event["period"] == "penalties":
            continue
        if event["type"] == "shot":
            if event["shot_outcome"] != "goal":
                continue
        elif event["type"] != "own_goal":
            continue
        if event["id"] in voided_ids:
            continue
        entry_id = event["entry_id"]
        if entry_id not in scores:
            continue
        scoring_entry_id = entry_id
        if event["type"] == "own_goal":
            scoring_entry_id = away_entry_id if entry_id == home_entry_id else home_entry_id
        scores[scoring_entry_id] += 1
    return scores[home_entry_id], scores[away_entry_id]
