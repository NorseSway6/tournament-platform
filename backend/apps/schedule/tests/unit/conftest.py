import pytest

from apps.schedule.domain.planning import MatchPlanningPolicy


@pytest.fixture
def planning():
    return MatchPlanningPolicy()
