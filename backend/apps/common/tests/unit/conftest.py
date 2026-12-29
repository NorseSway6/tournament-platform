import pytest
from django.core.cache import cache


@pytest.fixture
def local_cache(isolated_cache):
    return cache
