from types import SimpleNamespace

import pytest


@pytest.fixture
def photo_scenario(user_factory, memory_storage):
    return SimpleNamespace(user=user_factory())
