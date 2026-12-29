import pytest

from apps.matches.models import MatchEvent

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "fields",
    [
        {"reason_code": None},
        {"reason_code": "violent_conduct"},
        {"reason_code": "other", "reason_note": " "},
    ],
)
def test_invalid_card_reason_rejected(client, live_match, caution, fields):
    response = client.post(
        live_match.events_path,
        caution(**fields),
        content_type="application/json",
        **live_match.judge_headers,
    )
    assert response.status_code == 422
    assert not MatchEvent.objects.filter(match=live_match.match).exists()


def test_second_caution_generates_system_dismissal(client, live_match, caution):
    for sequence in (1, 2):
        response = client.post(
            live_match.events_path,
            caution(sequence),
            content_type="application/json",
            **live_match.judge_headers,
        )
        assert response.status_code == 201
    body = response.json()
    generated = body["generated_events"]
    assert len(generated) == 1
    assert generated[0]["derived_from_event_id"] == body["event"]["id"]
    assert generated[0]["source"] == "system"
    assert generated[0]["card_reason"]["code"] == "second_caution"
