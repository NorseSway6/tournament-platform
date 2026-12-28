from datetime import timedelta

import pytest
from django.utils import timezone

from apps.identity_access.models import User
from apps.matches.models import Match
from apps.organizations.models import Organization, OrganizationMember
from apps.registrations.models import TournamentEntry
from apps.teams.models import Team
from apps.tournaments.models import Stage, Tournament
from bootstrap.container import auth_use_cases


@pytest.mark.django_db
def test_organizer_creates_and_lists_matches_on_same_url(client):
    organizer = User.objects.create_user(username="match-organizer", email="organizer@example.com")
    organization = Organization.objects.create(name="Club", slug="match-club")
    OrganizationMember.objects.create(organization=organization, user=organizer, role="organizer")
    tournament = Tournament.objects.create(organization=organization, name="League", slug="league")
    stage = Stage.objects.create(tournament=tournament, ord=1, name="League", kind="league")
    entries = [
        TournamentEntry.objects.create(
            tournament=tournament,
            team=Team.objects.create(name=name, captain=organizer),
            status=TournamentEntry.Status.ACCEPTED,
        )
        for name in ("Home", "Away")
    ]
    token = auth_use_cases.create_token_pair(organizer)["access_token"]
    headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"}
    path = f"/api/v1/organizer/tournaments/{tournament.id}/matches"
    payload = {
        "stage_id": stage.id,
        "home_entry_id": entries[0].id,
        "away_entry_id": entries[1].id,
        "scheduled_at": (timezone.now() + timedelta(days=1)).isoformat(),
        "duration_min": 60,
    }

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
