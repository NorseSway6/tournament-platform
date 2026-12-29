import pytest
from django.db import DatabaseError
from django.test import AsyncClient


@pytest.fixture
def asgi_client():
    return AsyncClient()


@pytest.fixture
def unavailable_database(mocker):
    mocker.patch("bootstrap.api.connection.ensure_connection", side_effect=DatabaseError)
