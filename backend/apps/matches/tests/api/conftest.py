from datetime import timedelta

import pytest
from django.utils import timezone


@pytest.fixture
def organizer_match_request(tournament_scenario, entry_factory, auth_headers):
    scenario = tournament_scenario
    home = entry_factory("Home")
    away = entry_factory("Away")
    path = f"/api/v1/organizer/tournaments/{scenario.tournament.id}/matches"
    payload = {
        "stage_id": scenario.stage.id,
        "home_entry_id": home.id,
        "away_entry_id": away.id,
        "scheduled_at": (timezone.now() + timedelta(days=1)).isoformat(),
        "duration_min": 60,
    }
    return path, payload, auth_headers(scenario.organizer), scenario.tournament
