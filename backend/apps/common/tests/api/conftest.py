import pytest
from django.test import AsyncClient


@pytest.fixture
def asgi_client():
    return AsyncClient()
