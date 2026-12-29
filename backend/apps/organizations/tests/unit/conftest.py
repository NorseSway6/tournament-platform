import pytest

from apps.organizations.domain.entities import OrganizationMember


@pytest.fixture
def member_factory():
    return lambda role: OrganizationMember(1, role)
