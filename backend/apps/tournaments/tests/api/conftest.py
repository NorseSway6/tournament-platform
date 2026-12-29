import pytest


@pytest.fixture
def regulation_api(tournament_scenario, auth_headers):
    return (
        f"/api/v1/organizer/tournaments/{tournament_scenario.tournament.id}/regulation",
        auth_headers(tournament_scenario.organizer),
    )
