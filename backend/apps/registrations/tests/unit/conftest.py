import pytest

from apps.registrations.domain.entities import RegistrationRosterPolicy


@pytest.fixture
def roster_policy():
    return RegistrationRosterPolicy()
