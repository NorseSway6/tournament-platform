import pytest


@pytest.fixture
def captain_lineup(match_scenario, auth_headers):
    scenario = match_scenario
    return (
        f"/api/v1/matches/{scenario.match.id}/lineup",
        auth_headers(scenario.home.team.captain),
        {
            "players": [
                {"entry_player_id": scenario.player.id, "is_starter": True, "role": "captain"}
            ]
        },
    )
