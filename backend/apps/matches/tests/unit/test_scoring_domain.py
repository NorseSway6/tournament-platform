from apps.matches.domain.scoring import score_events


def test_score_from_active_goals_and_own_goals():
    events = [
        {
            "id": 1,
            "type": "shot",
            "entry_id": 1,
            "target_event_id": None,
            "period": "first_half",
            "shot_outcome": "goal",
        },
        {
            "id": 2,
            "type": "own_goal",
            "entry_id": 2,
            "target_event_id": None,
            "period": "first_half",
            "shot_outcome": None,
        },
        {
            "id": 3,
            "type": "void",
            "entry_id": None,
            "target_event_id": 1,
            "period": None,
            "shot_outcome": None,
        },
    ]
    assert score_events(1, 2, events) == (1, 0)
