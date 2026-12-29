import pytest

from apps.teams.domain.entities import Team


@pytest.fixture
def team():
    return Team(1, 10)
