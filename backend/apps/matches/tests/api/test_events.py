import pytest

from apps.matches.models import MatchEvent

pytestmark = pytest.mark.django_db


def test_goal_request_is_idempotent(client, live_match, event_factory):
    payload = event_factory()
    response = client.post(
        live_match.events_path, payload, content_type="application/json", **live_match.judge_headers
    )
    assert response.status_code == 201, response.content
    assert response.json()["home_score"] == 1
    assert response.json()["event"]["id"] == payload["id"]
    repeated = client.post(
        live_match.events_path, payload, content_type="application/json", **live_match.judge_headers
    )
    assert repeated.status_code == 200
    assert repeated.json()["home_score"] == 1
    assert MatchEvent.objects.filter(match=live_match.match).count() == 1
    assert client.get(live_match.events_path).json()["items"][0]["id"] == payload["id"]


def test_goal_with_opponent_assist_rejected(client, live_match, event_factory):
    payload = event_factory(assistant_entry_player_id=live_match.opponent.id)
    response = client.post(
        live_match.events_path, payload, content_type="application/json", **live_match.judge_headers
    )
    assert response.status_code == 422
    assert not MatchEvent.objects.filter(match=live_match.match).exists()


def test_guest_cannot_append_event(client, live_match, event_factory):
    assert (
        client.post(
            live_match.events_path, event_factory(), content_type="application/json"
        ).status_code
        == 401
    )
    assert not MatchEvent.objects.filter(match=live_match.match).exists()
