import pytest

from apps.tournaments.domain.entities import Tournament


@pytest.fixture
def tournament():
    return Tournament(1, "registration")
