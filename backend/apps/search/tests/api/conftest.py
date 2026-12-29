import pytest

from apps.tournaments.models import Tournament


@pytest.fixture
def searchable_players(tournament_scenario, entry_factory, player_factory):
    public = entry_factory("Visible club")
    private = Tournament.objects.create(
        organization=tournament_scenario.organization,
        name="Hidden",
        slug="hidden",
        status="ongoing",
        visibility="private",
    )
    hidden = entry_factory("Hidden club", tournament=private)
    visible = player_factory(public, first_name="Alice", last_name="Visible")
    player_factory(hidden, first_name="Alice", last_name="Hidden")
    return visible
