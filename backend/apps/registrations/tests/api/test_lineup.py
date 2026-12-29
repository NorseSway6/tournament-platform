import pytest

from apps.registrations.models import MatchLineup

pytestmark = pytest.mark.django_db


def test_lineup_submission_requires_open_window(client, match_scenario, captain_lineup):
    path, headers, payload = captain_lineup
    response = client.put(path, payload, content_type="application/json", **headers)
    assert response.status_code == 409
    assert not MatchLineup.objects.filter(match=match_scenario.match).exists()
    match_scenario.match.status = "lineups_open"
    match_scenario.match.save(update_fields=["status"])
    response = client.put(path, payload, content_type="application/json", **headers)
    assert response.status_code == 200
    assert response.json()["status"] == "draft"
    submitted = client.post(f"{path}/submit", **headers)
    assert submitted.status_code == 200
    assert (
        MatchLineup.objects.get(match=match_scenario.match, entry=match_scenario.home).status
        == "submitted"
    )
    assert client.put(path, payload, content_type="application/json", **headers).status_code == 409


def test_lineup_cannot_contain_opponent(client, match_scenario, captain_lineup):
    path, headers, payload = captain_lineup
    match_scenario.match.status = "lineups_open"
    match_scenario.match.save(update_fields=["status"])
    payload["players"][0]["entry_player_id"] = match_scenario.opponent.id
    assert client.put(path, payload, content_type="application/json", **headers).status_code == 422
    assert not MatchLineup.objects.filter(match=match_scenario.match).exists()
