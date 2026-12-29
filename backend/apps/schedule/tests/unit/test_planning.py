import pytest

from apps.common.errors import ConflictError, DomainValidationError


@pytest.mark.parametrize("status", ["live", "finished", "confirmed", "cancelled"])
def test_started_match_cannot_be_rescheduled(planning, status):
    with pytest.raises(ConflictError):
        planning.require_movable(status)


@pytest.mark.parametrize("status", ["scheduled", "lineups_open", "postponed"])
def test_scheduled_match_can_be_rescheduled(planning, status):
    planning.require_movable(status)


@pytest.mark.parametrize(
    "method,args",
    [
        ("require_distinct_entries", (1, 1)),
        ("require_accepted_entries", (1, 2, {1})),
        ("require_unique_officials", ([1, 1],)),
        ("require_referee_pool", ([1, 2], {1})),
        ("require_active_officials", ([1, 2], {1})),
        ("require_venue", (False,)),
    ],
)
def test_invalid_match_planning_rejected(planning, method, args):
    with pytest.raises(DomainValidationError):
        getattr(planning, method)(*args)
