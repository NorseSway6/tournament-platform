from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from apps.identity_access.domain.entities import TokenSession, UserAccount


@pytest.fixture
def token_session():
    now = datetime(2026, 12, 29, tzinfo=UTC)

    def create(*, active=True, seconds=60):
        return TokenSession(uuid4(), now + timedelta(seconds=seconds), UserAccount(1, active)), now

    return create
