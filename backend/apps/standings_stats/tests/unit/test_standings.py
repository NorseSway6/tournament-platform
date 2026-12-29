import pytest

from apps.standings_stats.domain.standings import StageMatch, calculate_standings


@pytest.mark.parametrize(
    "home_score,away_score,home_points,away_points", [(2, 1, 3, 0), (1, 1, 1, 1), (0, 1, 0, 3)]
)
def test_league_points_and_goal_difference(
    league, home_score, away_score, home_points, away_points
):
    entries, stages = league
    result = calculate_standings(
        1, {}, entries, [StageMatch(1, 2, home_score, away_score, 1, None)], stages, {}, {}
    )
    rows = {row["entry_id"]: row for row in result["stages"][0]["items"]}
    assert (rows[1]["points"], rows[2]["points"]) == (home_points, away_points)
    assert rows[1]["goal_difference"] == home_score - away_score
    assert rows[2]["goal_difference"] == away_score - home_score
    assert rows[3]["played"] == 0


def test_custom_regulation_and_unplayed_match(league):
    entries, stages = league
    result = calculate_standings(
        1,
        {"standings": {"points_for_win": 5}},
        entries,
        [StageMatch(1, 2, 2, 1, 1, None), StageMatch(1, 3, None, None, 1, None)],
        stages,
        {},
        {},
    )
    rows = result["stages"][0]["items"]
    assert rows[0]["entry_id"] == 1
    assert rows[0]["points"] == 5
    assert rows[0]["played"] == 1
