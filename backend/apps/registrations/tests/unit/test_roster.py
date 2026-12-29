import pytest

from apps.common.errors import ConflictError, DomainValidationError, ForbiddenError
from apps.registrations.domain.policies import check_lineup, validate_roster_uniqueness


@pytest.mark.parametrize(
    "players",
    [
        [{"number": 2}, {"number": 2}],
        [{"number": 2, "player_id": 1}, {"number": 3, "player_id": 1}],
    ],
)
def test_duplicate_players_or_numbers_rejected(players):
    with pytest.raises(DomainValidationError):
        validate_roster_uniqueness(players)


@pytest.mark.parametrize(
    "user,creator,existing", [(2, None, False), (None, 2, False), (None, None, False)]
)
def test_foreign_player_cannot_be_added(roster_policy, user, creator, existing):
    with pytest.raises(ForbiddenError):
        roster_policy.require_player_owner(1, user, creator, existing)


def test_player_cannot_be_active_in_two_teams(roster_policy):
    with pytest.raises(ConflictError):
        roster_policy.require_available(True)


@pytest.mark.parametrize(
    "slots",
    [
        [],
        [(False, "captain", "active")],
        [(True, "player", "active")],
        [(True, "captain", "removed")],
        [(True, "captain", "active"), (False, "captain", "active")],
    ],
)
def test_incomplete_lineup_has_issues(slots):
    assert check_lineup(slots)[2]


def test_complete_lineup_can_be_submitted():
    assert check_lineup([(True, "captain", "active"), (False, "player", "active")]) == (1, 1, [])
