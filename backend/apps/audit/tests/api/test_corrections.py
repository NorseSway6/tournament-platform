import pytest

from apps.audit.models import ProtocolCorrectionAudit
from apps.matches.models import MatchEvent

pytestmark = pytest.mark.django_db


def test_correction_records_actor_reason_and_event_links(client, live_match, correction_api):
    path, headers, payload = correction_api
    response = client.post(path, payload, content_type="application/json", **headers)
    assert response.status_code == 200, response.content
    assert response.json()["home_score"] == 0
    record = ProtocolCorrectionAudit.objects.get(match=live_match.match)
    assert str(record.target_event_id) == payload["target_event_id"]
    assert record.actor_reference == f"user:{live_match.organizer.id}"
    assert record.reason == payload["reason"]
    assert record.void_event.type == MatchEvent.Type.VOID
    assert record.void_event.target_event_id == record.target_event_id
    assert record.replacement_event_id is None
    assert client.post(path, payload, content_type="application/json", **headers).status_code == 409
    assert ProtocolCorrectionAudit.objects.filter(match=live_match.match).count() == 1


def test_judge_cannot_create_organizer_correction(client, live_match, correction_api):
    path, _, payload = correction_api
    assert (
        client.post(
            path, payload, content_type="application/json", **live_match.judge_headers
        ).status_code
        == 403
    )
    assert not ProtocolCorrectionAudit.objects.filter(match=live_match.match).exists()


@pytest.mark.parametrize(
    "event_type,reason_code", [("yellow", "dissent"), ("red", "violent_conduct"), ("sub", None)]
)
def test_correction_cannot_reference_player_outside_submitted_lineup(
    client, live_match, correction_api, outside_lineup_player, event_type, reason_code
):
    path, headers, payload = correction_api
    replacement = {
        "type": event_type,
        "entry_id": live_match.home.id,
        "entry_player_id": outside_lineup_player.id,
        "reason_code": reason_code,
        "period": "first_half",
    }
    if event_type == "sub":
        replacement["related_entry_player_id"] = live_match.player.id
    payload.update(action="replace", replacement=replacement)

    response = client.post(path, payload, content_type="application/json", **headers)

    assert response.status_code == 422, response.content
    assert not ProtocolCorrectionAudit.objects.filter(match=live_match.match).exists()
    assert MatchEvent.objects.filter(match=live_match.match).count() == 1
    live_match.match.refresh_from_db()
    assert live_match.match.home_score == 1


@pytest.mark.parametrize(
    "event_type,reason_code", [("yellow", "dissent"), ("red", "violent_conduct"), ("sub", None)]
)
def test_correction_accepts_players_in_submitted_lineup(
    client, live_match, correction_api, submitted_lineup, event_type, reason_code
):
    path, headers, payload = correction_api
    replacement = {
        "type": event_type,
        "entry_id": live_match.home.id,
        "entry_player_id": live_match.player.id,
        "reason_code": reason_code,
        "period": "first_half",
    }
    if event_type == "sub":
        replacement["related_entry_player_id"] = submitted_lineup.id
    payload.update(action="replace", replacement=replacement)

    response = client.post(path, payload, content_type="application/json", **headers)

    assert response.status_code == 200, response.content
    record = ProtocolCorrectionAudit.objects.get(match=live_match.match)
    assert record.replacement_event.type == event_type
    assert record.replacement_event.player_id == live_match.player.id
    assert response.json()["home_score"] == 0


def test_correction_can_replace_caution_that_generated_dismissal(
    client, live_match, event_factory, auth_headers
):
    for sequence in (1, 2):
        caution = event_factory(
            sequence, type="yellow", reason_code="dissent", shot_outcome=None, goal_kind=None
        )
        response = client.post(
            live_match.events_path,
            caution,
            content_type="application/json",
            **live_match.judge_headers,
        )
        assert response.status_code == 201, response.content

    dismissal_id = response.json()["generated_events"][0]["id"]
    response = client.post(
        f"/api/v1/organizer/matches/{live_match.match.id}/corrections",
        {
            "target_event_id": caution["id"],
            "action": "replace",
            "reason": "Incorrect caution reason",
            "replacement": {
                "type": "yellow",
                "entry_id": live_match.home.id,
                "entry_player_id": live_match.player.id,
                "reason_code": "delaying_restart",
                "period": "first_half",
            },
        },
        content_type="application/json",
        **auth_headers(live_match.organizer),
    )

    assert response.status_code == 200, response.content
    result = response.json()
    assert MatchEvent.objects.filter(
        match=live_match.match, type="void", target_event_id=dismissal_id
    ).exists()
    assert MatchEvent.objects.filter(
        match=live_match.match, type="red", derived_from_event_id=result["replacement_event"]["id"]
    ).exists()
