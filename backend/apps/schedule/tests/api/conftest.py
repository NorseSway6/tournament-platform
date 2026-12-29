import pytest


@pytest.fixture
def venue_api(tournament_scenario, auth_headers):
    return (
        f"/api/v1/organizer/organizations/{tournament_scenario.organization.id}/venues",
        auth_headers(tournament_scenario.organizer),
    )
