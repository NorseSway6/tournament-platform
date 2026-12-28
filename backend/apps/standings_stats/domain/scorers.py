from typing import Protocol


class ScorerCalculator(Protocol):
    def __call__(self, rows: list[dict]) -> list[dict]: ...


def aggregate_scorers(rows: list[dict]) -> list[dict]:
    scorers: dict[int, dict] = {}
    for row in rows:
        player_id = row["player__player_id"]
        scorer = scorers.get(player_id)
        if scorer is None:
            scorer = {
                "player_id": player_id,
                "player_name": " ".join(
                    part
                    for part in (
                        row["player__player__last_name"],
                        row["player__player__first_name"],
                        row["player__player__middle_name"],
                    )
                    if part
                ),
                "team_id": row["entry__team_id"],
                "team_name": row["entry__team__name"],
                "goals": 0,
            }
            scorers[player_id] = scorer
        scorer["goals"] += row["goals"]

    return sorted(
        scorers.values(),
        key=lambda scorer: (
            -scorer["goals"],
            scorer["player_name"].casefold(),
            scorer["player_id"],
        ),
    )
