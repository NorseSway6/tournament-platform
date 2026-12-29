import pytest

from apps.registrations.models import TournamentEntry
from apps.teams.models import Team

pytestmark = pytest.mark.django_db


def test_captain_can_submit_one_entry_for_owned_team(
    client, tournament_scenario, user_factory, auth_headers
):
    captain = user_factory()
    team = Team.objects.create(name="New club", captain=captain)
    path = f"/api/v1/tournaments/{tournament_scenario.tournament.id}/entries"
    payload = {"team_id": team.id}
    headers = auth_headers(captain)
    response = client.post(path, payload, content_type="application/json", **headers)
    assert response.status_code == 201
    assert response.json()["status"] == "pending"
    assert (
        TournamentEntry.objects.filter(tournament=tournament_scenario.tournament, team=team).count()
        == 1
    )
    assert client.post(path, payload, content_type="application/json", **headers).status_code == 409
    assert (
        TournamentEntry.objects.filter(tournament=tournament_scenario.tournament, team=team).count()
        == 1
    )


def test_captain_cannot_submit_another_captains_team(
    client, tournament_scenario, user_factory, auth_headers
):
    captain = user_factory()
    other = user_factory()
    Team.objects.create(name="Own club", captain=captain)
    foreign = Team.objects.create(name="Foreign club", captain=other)
    response = client.post(
        f"/api/v1/tournaments/{tournament_scenario.tournament.id}/entries",
        {"team_id": foreign.id},
        content_type="application/json",
        **auth_headers(captain),
    )
    assert response.status_code == 403
    assert not TournamentEntry.objects.filter(
        tournament=tournament_scenario.tournament, team=foreign
    ).exists()
