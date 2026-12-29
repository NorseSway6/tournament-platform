import pytest

from apps.common.errors import ConflictError, DomainValidationError
from apps.organizations.domain.entities import require_member_role
from apps.organizations.domain.policies import validate_changes


@pytest.mark.parametrize(
    "role,others,allowed",
    [("organizer", False, False), ("organizer", True, True), ("referee", False, True)],
)
def test_member_removal_preserves_an_organizer(member_factory, role, others, allowed):
    member = member_factory(role)
    if allowed:
        member.require_removable(others)
    else:
        with pytest.raises(ConflictError) as error:
            member.require_removable(others)
        assert error.value.code == "last_organizer"


@pytest.mark.parametrize("changes", [{}, {"name": None}, {"city": None}])
def test_empty_or_null_changes_rejected(changes):
    with pytest.raises(DomainValidationError):
        validate_changes(changes)


def test_unknown_member_role_rejected():
    with pytest.raises(DomainValidationError):
        require_member_role("captain")
