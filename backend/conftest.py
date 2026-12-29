import itertools
from types import SimpleNamespace
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model


@pytest.fixture
def isolated_cache(settings):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": uuid4().hex,
        }
    }


@pytest.fixture
def client(client, isolated_cache):
    return client


@pytest.fixture
def user_factory(db):
    sequence = itertools.count(1)

    def create(**fields):
        number = next(sequence)
        defaults = {"username": f"test-user-{number}", "email": f"test-user-{number}@example.test"}
        return get_user_model().objects.create_user(**(defaults | fields))

    return create


@pytest.fixture
def auth_headers():
    from bootstrap.container import auth_use_cases

    def headers(user):
        token = auth_use_cases.create_token_pair(user)["access_token"]
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    return headers


@pytest.fixture
def tournament_scenario(user_factory):
    from apps.organizations.models import Organization, OrganizationMember
    from apps.tournaments.models import Stage, Tournament

    organizer = user_factory()
    organization = Organization.objects.create(name="Test organization", slug="test-org")
    OrganizationMember.objects.create(organization=organization, user=organizer, role="organizer")
    tournament = Tournament.objects.create(
        name="Test cup",
        slug="test-cup",
        organization=organization,
        status=Tournament.Status.REGISTRATION,
        visibility=Tournament.Visibility.PUBLIC,
    )
    stage = Stage.objects.create(tournament=tournament, ord=1, name="League", kind="league")
    return SimpleNamespace(
        organizer=organizer, organization=organization, tournament=tournament, stage=stage
    )


@pytest.fixture
def entry_factory(tournament_scenario, user_factory):
    from apps.registrations.models import TournamentEntry
    from apps.teams.models import Team

    def create(name, *, tournament=None, status="accepted", captain=None):
        team = Team.objects.create(name=name, captain=captain or user_factory())
        return TournamentEntry.objects.create(
            tournament=tournament or tournament_scenario.tournament, team=team, status=status
        )

    return create


@pytest.fixture
def player_factory():
    from apps.registrations.models import EntryPlayer
    from apps.teams.models import Player

    def create(entry, number=9, **fields):
        player = Player.objects.create(
            **({"first_name": "Test", "last_name": f"Player{number}"} | fields)
        )
        return EntryPlayer.objects.create(entry=entry, player=player, number=number)

    return create


@pytest.fixture
def match_scenario(tournament_scenario, entry_factory, player_factory, user_factory):
    from apps.matches.models import Match
    from apps.schedule.models import MatchOfficial

    scenario = tournament_scenario
    scenario.home = entry_factory("Home FC")
    scenario.away = entry_factory("Away FC")
    scenario.player = player_factory(scenario.home)
    scenario.opponent = player_factory(scenario.away)
    scenario.referee = user_factory()
    scenario.match = Match.objects.create(
        tournament=scenario.tournament,
        stage=scenario.stage,
        home_entry=scenario.home,
        away_entry=scenario.away,
        status="scheduled",
    )
    MatchOfficial.objects.create(match=scenario.match, official=scenario.referee, role="referee")
    return scenario


@pytest.fixture
def live_match(match_scenario, client, auth_headers):
    from apps.tournaments.models import Tournament

    scenario = match_scenario
    scenario.tournament.status = Tournament.Status.ONGOING
    scenario.tournament.save(update_fields=["status"])
    scenario.judge_headers = auth_headers(scenario.referee)
    response = client.post(f"/api/v1/matches/{scenario.match.id}/lease", **scenario.judge_headers)
    assert response.status_code == 200, response.content
    scenario.lease_token = response.json()["lease_token"]
    scenario.device_id = str(uuid4())
    scenario.events_path = f"/api/v1/matches/{scenario.match.id}/events"
    return scenario


@pytest.fixture
def event_factory(live_match):
    def create(sequence=1, **fields):
        return {
            "id": str(uuid4()),
            "device_id": live_match.device_id,
            "client_seq": sequence,
            "lease_token": live_match.lease_token,
            "type": "shot",
            "period": "first_half",
            "entry_id": live_match.home.id,
            "entry_player_id": live_match.player.id,
            "shot_outcome": "goal",
            "goal_kind": "open_play",
        } | fields

    return create


@pytest.fixture
def png_upload():
    from io import BytesIO

    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image

    def upload(*, size=(800, 600), name="avatar.png", exif=None):
        stream = BytesIO()
        image = Image.new("RGB", size, "blue")
        options = {"exif": exif} if exif is not None else {}
        image.save(stream, format="PNG", **options)
        return SimpleUploadedFile(name, stream.getvalue(), content_type="image/png")

    return upload


@pytest.fixture
def memory_storage(settings):
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
