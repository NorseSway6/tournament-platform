from uuid import uuid4

import pytest

from apps.standings_stats.domain.snapshots import EntrySnapshot, EventSnapshot, MatchSnapshot


@pytest.fixture
def match_snapshot():
    return MatchSnapshot(1, 1, 2, EntrySnapshot(1, "Home"), EntrySnapshot(2, "Away"))


@pytest.fixture
def shot():
    def create(outcome):
        return EventSnapshot(
            uuid4(), 1, "shot", outcome, None, None, None, None, None, None, None, None
        )

    return create


@pytest.fixture
def league():
    from apps.standings_stats.domain.standings import StandingEntry, StandingStage

    return [
        StandingEntry(1, 1, "Home"),
        StandingEntry(2, 2, "Away"),
        StandingEntry(3, 3, "Idle"),
    ], [StandingStage(1, "League", "league", [])]
