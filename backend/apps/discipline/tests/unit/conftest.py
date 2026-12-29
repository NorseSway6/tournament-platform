from uuid import uuid4

import pytest

from apps.discipline.domain.dismissals import CardEvent, SecondCautionPolicy


@pytest.fixture
def dismissal_policy():
    return SecondCautionPolicy()


@pytest.fixture
def card_pair():
    return CardEvent(uuid4(), 1, 2, 1), CardEvent(uuid4(), 1, 2, 2)
