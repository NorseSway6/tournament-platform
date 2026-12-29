import pytest

from apps.matches.domain.entities import Match, MatchLease, MatchResult


@pytest.fixture
def card_event():
    return {
        "type": "yellow",
        "entry_id": 1,
        "entry_player_id": 2,
        "reason_code": "unsporting_behavior",
        "reason_note": None,
        "period": "first_half",
    }


@pytest.fixture
def match() -> Match:
    return Match(
        1,
        "scheduled",
        1,
        2,
        MatchResult(None, None, "played"),
        MatchLease(None, None, None),
        None,
        None,
        None,
    )
