import pytest
from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart

from apps.media_assets.infrastructure.adapters.images import normalize_avatar
from apps.organizations.models import Organization
from apps.registrations.models import EntryPlayer, TournamentEntry
from apps.teams.models import Player, Team
from apps.tournaments.models import Tournament
from bootstrap.container import auth_use_cases, profile_use_cases


@pytest.mark.django_db
def test_me_endpoint_returns_private_profile_photo_url(photo_scenario, png_upload):
    scenario = photo_scenario
    profile_use_cases.set_photo(scenario.user.pk, png_upload())
    tokens = auth_use_cases.create_token_pair(scenario.user)
    response = scenario.client.get(
        "/api/v1/me", HTTP_AUTHORIZATION=f"Bearer {tokens['access_token']}"
    )
    assert response.status_code == 200
    assert response.json()["profile"]["avatar_url"]


@pytest.mark.django_db
def test_put_avatar_endpoint_accepts_multipart_file(photo_scenario, png_upload):
    scenario = photo_scenario
    tokens = auth_use_cases.create_token_pair(scenario.user)
    body = encode_multipart(BOUNDARY, {"file": png_upload()})
    response = scenario.client.put(
        "/api/v1/me/avatar",
        body,
        content_type=MULTIPART_CONTENT,
        HTTP_AUTHORIZATION=f"Bearer {tokens['access_token']}",
    )
    assert response.status_code == 200
    assert response.json()["photo_url"]


@pytest.mark.django_db
def test_public_player_endpoint_returns_photo_url(photo_scenario, png_upload):
    scenario = photo_scenario
    organization = Organization.objects.create(slug="public-photo-org", name="Photo Org")
    tournament = Tournament.objects.create(
        organization=organization,
        slug="public-photo-cup",
        name="Photo Cup",
        status=Tournament.Status.ONGOING,
        visibility=Tournament.Visibility.PUBLIC,
    )
    team = Team.objects.create(name="Public Photo FC", city="Almaty", captain=scenario.user)
    entry = TournamentEntry.objects.create(
        tournament=tournament, team=team, status=TournamentEntry.Status.ACCEPTED
    )
    player = Player.objects.create(first_name="Alex", last_name="Public")
    EntryPlayer.objects.create(entry=entry, player=player, number=7)
    image, extension = normalize_avatar(png_upload())
    player.photo.save(f"photo.{extension}", image)
    response = scenario.client.get(f"/api/v1/players/{player.pk}")
    assert response.status_code == 200
    assert response.json()["photo_url"]
