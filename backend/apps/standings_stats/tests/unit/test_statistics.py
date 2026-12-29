import pytest

from apps.standings_stats.domain.match_statistics import calculate_statistics


@pytest.mark.parametrize(
    "outcome,on_target,off_target,blocked,saves",
    [
        ("goal", 1, 0, 0, 0),
        ("saved", 1, 0, 0, 1),
        ("off_target", 0, 1, 0, 0),
        ("woodwork", 0, 1, 0, 0),
        ("blocked", 0, 0, 1, 0),
    ],
)
def test_shot_classification(match_snapshot, shot, outcome, on_target, off_target, blocked, saves):
    result = calculate_statistics(match_snapshot, [shot(outcome)])
    home = result["home"]["stats"]
    assert home["shots_total"] == 1
    assert (home["shots_on_target"], home["shots_off_target"], home["shots_blocked"]) == (
        on_target,
        off_target,
        blocked,
    )
    assert result["away"]["stats"]["saves"] == saves
    assert not result["home"]["players"]


def test_empty_protocol_returns_zero_counters(match_snapshot):
    result = calculate_statistics(match_snapshot, [])
    assert all(value == 0 for value in result["home"]["stats"].values())
    assert all(value == 0 for value in result["away"]["stats"].values())
