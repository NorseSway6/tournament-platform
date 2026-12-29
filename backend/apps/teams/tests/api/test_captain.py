import pytest

from apps.teams.models import Team

pytestmark = pytest.mark.django_db


def test_captain_cannot_edit_other_team(client, entry_factory, auth_headers):
    home = entry_factory("Home")
    away = entry_factory("Away")
    path = f"/api/v1/teams/{home.team_id}"
    response = client.patch(
        path, {"name": "Stolen"}, content_type="application/json", **auth_headers(away.team.captain)
    )
    assert response.status_code == 403
    assert Team.objects.get(pk=home.team_id).name == "Home"


def test_team_creation_assigns_authenticated_captain(client, user_factory, auth_headers):
    user = user_factory()
    response = client.post(
        "/api/v1/teams", {"name": "New team"}, content_type="application/json", **auth_headers(user)
    )
    assert response.status_code == 201
    assert Team.objects.get(pk=response.json()["id"]).captain_id == user.id
    assert (
        client.post("/api/v1/teams", {"name": "Guest"}, content_type="application/json").status_code
        == 401
    )
