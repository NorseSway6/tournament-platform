import pytest

from apps.common.errors import ConflictError, DomainValidationError, ForbiddenError
from apps.teams.domain.entities import Player


@pytest.mark.parametrize("actor", [9, 11])
def test_only_current_captain_can_manage_team(team, actor):
    with pytest.raises(ForbiddenError):
        team.require_captain(actor)


def test_transfer_updates_captain_and_rejects_repeated_transfer(team):
    team.transfer(11)
    assert team.captain_id == 11
    with pytest.raises(ConflictError):
        team.transfer(11)


@pytest.mark.parametrize("name", ["", " ", "\t"])
def test_team_name_cannot_be_blank(team, name):
    with pytest.raises(DomainValidationError):
        team.normalize_changes({"name": name})


def test_linked_player_controls_photo():
    with pytest.raises(PermissionError):
        Player(1, 2).require_captain_photo_editable()
    Player(1, None).require_captain_photo_editable()
