import pytest

from apps.common.errors import ConflictError, DomainValidationError
from apps.tournaments.domain.entities import GroupAssignments, Regulation


@pytest.mark.parametrize("value", [-1, True, "3", 1.5])
def test_invalid_points_rejected(value):
    with pytest.raises(DomainValidationError):
        Regulation({"standings": {"points_for_win": value}})


def test_regulation_frozen_after_start(tournament):
    tournament.require_regulation_editable()
    tournament.transition(("registration",), "ongoing", "Invalid transition")
    with pytest.raises(ConflictError) as error:
        tournament.require_regulation_editable()
    assert error.value.code == "regulation_frozen"


def test_invalid_transition_does_not_change_status(tournament):
    with pytest.raises(ConflictError):
        tournament.transition(("ongoing",), "finished", "Invalid transition")
    assert tournament.status == "registration"


def test_duplicate_group_entries_rejected():
    with pytest.raises(DomainValidationError):
        GroupAssignments().validate_unique([1, 1])
