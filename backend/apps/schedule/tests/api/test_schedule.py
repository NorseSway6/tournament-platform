import pytest

from apps.schedule.models import MatchOfficial, Venue

pytestmark = pytest.mark.django_db


def test_venue_crud_without_leaking_other_organizations(client, venue_api, tournament_scenario):
    path, headers = venue_api
    response = client.post(path, {"name": "Pitch A"}, content_type="application/json", **headers)
    assert response.status_code == 201
    venue_id = response.json()["id"]
    assert Venue.objects.filter(id=venue_id, organization=tournament_scenario.organization).exists()
    assert client.get(path, **headers).json()["total"] == 1
    updated = client.patch(
        f"{path}/{venue_id}", {"name": "Pitch B"}, content_type="application/json", **headers
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Pitch B"
    assert client.delete(f"{path}/{venue_id}", **headers).status_code == 204
    assert not Venue.objects.filter(id=venue_id).exists()
    assert client.get(path).status_code == 401


def test_assignment_outside_referee_pool_rejected(
    client, match_scenario, auth_headers, user_factory
):
    scenario = match_scenario
    outsider = user_factory()
    path = f"/api/v1/organizer/matches/{scenario.match.id}/officials"
    response = client.put(
        path,
        {"officials": [{"official_id": outsider.id, "role": "referee"}]},
        content_type="application/json",
        **auth_headers(scenario.organizer),
    )
    assert response.status_code == 422
    assert list(
        MatchOfficial.objects.filter(match=scenario.match).values_list("official_id", flat=True)
    ) == [scenario.referee.id]
