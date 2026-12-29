import pytest

from apps.identity_access.domain.policies import InvalidCredentialsError


@pytest.mark.parametrize("active,seconds", [(False, 60), (True, 0), (True, -1)])
def test_invalid_session_cannot_be_refreshed(token_session, active, seconds):
    session, now = token_session(active=active, seconds=seconds)
    with pytest.raises(InvalidCredentialsError):
        session.require_refreshable(now)


def test_active_unexpired_session_can_be_refreshed(token_session):
    session, now = token_session()
    session.require_refreshable(now)
