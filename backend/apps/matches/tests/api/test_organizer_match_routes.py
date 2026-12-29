import pytest

from apps.matches.models import Match


@pytest.mark.django_db
def test_organizer_creates_and_lists_matches_on_same_url(client, organizer_match_request):
    path, payload, headers, tournament = organizer_match_request

    created = client.post(path, payload, content_type="application/json", **headers)
    assert created.status_code == 201, created.content
    match_id = created.json()["id"]
    assert Match.objects.filter(pk=match_id, tournament=tournament).exists()

    listed = client.get(path, {"status": "scheduled", "page_size": 1}, **headers)
    assert listed.status_code == 200, listed.content
    page = listed.json()
    assert page["total"] == 1
    assert page["items"][0]["id"] == match_id
    assert page["page_size"] == 1
    assert client.get(path).status_code == 401
    assert client.post(path, payload, content_type="application/json").status_code == 401
