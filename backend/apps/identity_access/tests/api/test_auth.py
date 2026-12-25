import json
from datetime import timedelta

import pytest
from django.core import signing
from django.utils import timezone

from apps.identity_access.models import TokenSession, User
from apps.matches.models import Match
from apps.organizations.models import Organization, OrganizationMember
from apps.schedule.models import MatchOfficial
from apps.teams.models import Team
from apps.tournaments.models import Stage, Tournament

pytestmark = pytest.mark.django_db

PASSWORD = "A-private-example-42!"


def post(client, endpoint, payload):
    return client.post(
        f"/api/v1/auth/{endpoint}", json.dumps(payload), content_type="application/json"
    )


def bearer(token):
    return {"HTTP_AUTHORIZATION": f"Bearer {token}"}


def test_registration_login_rotation_and_logout(client):
    data = {"username": "identity-pilot", "email": " PILOT@example.com ", "password": PASSWORD}
    response = post(client, "register", data)
    assert response.status_code == 201
    tokens = response.json()
    user = User.objects.get(username=data["username"])
    assert user.email == "pilot@example.com"
    assert user.check_password(PASSWORD)
    assert tokens["user"]["id"] == user.pk
    assert tokens["expires_in"] == 900
    assert not TokenSession.objects.filter(refresh_token_hash=tokens["refresh_token"]).exists()
    assert client.get("/api/v1/me", **bearer(tokens["access_token"])).status_code == 200
    assert post(client, "register", data).status_code == 409
    assert post(client, "login", {"identifier": user.email, "password": "wrong"}).status_code == 401
    login = post(client, "login", {"identifier": user.email.upper(), "password": PASSWORD})
    assert login.status_code == 200
    old = login.json()
    rotated = post(client, "refresh", {"refresh_token": old["refresh_token"]})
    assert rotated.status_code == 200
    new = rotated.json()
    assert old["refresh_token"] != new["refresh_token"]
    assert post(client, "refresh", {"refresh_token": old["refresh_token"]}).status_code == 401
    assert post(client, "logout", {"refresh_token": new["refresh_token"]}).status_code == 204
    assert client.get("/api/v1/me", **bearer(new["access_token"])).status_code == 401
    assert post(client, "refresh", {"refresh_token": new["refresh_token"]}).status_code == 401


def test_profile_role_context_and_inactive_user(client):
    user = User.objects.create_user(
        username="captain-organizer", email="co@example.com", password=PASSWORD
    )
    team = Team.objects.create(name="Pilot", captain=user)
    organization = Organization.objects.create(name="Pilot org", slug="pilot-org")
    OrganizationMember.objects.create(organization=organization, user=user, role="organizer")
    token = post(client, "login", {"identifier": user.username, "password": PASSWORD}).json()[
        "access_token"
    ]
    result = client.get("/api/v1/me", **bearer(token))
    assert result.status_code == 200
    roles = result.json()["roles"]
    assert roles["captain"]["teams"][0]["id"] == team.pk
    assert roles["organizer"]["organizations"][0]["id"] == organization.pk
    assert roles["judge"] == {"enabled": False, "matches": []}
    assert roles["admin"] == {"enabled": False}
    user.is_active = False
    user.save(update_fields=["is_active"])
    assert client.get("/api/v1/me", **bearer(token)).status_code == 401
    assert client.get("/api/v1/me").status_code == 401


def test_avatar_validation_and_deletion(client):
    user = User.objects.create_user(
        username="avatar-pilot", email="avatar@example.com", password=PASSWORD
    )
    token = post(client, "login", {"identifier": user.username, "password": PASSWORD}).json()[
        "access_token"
    ]
    assert client.delete("/api/v1/me/avatar", **bearer(token)).status_code == 204
    assert client.delete("/api/v1/me/avatar").status_code == 401


def test_existing_signed_session_and_judge_context(client):
    user = User.objects.create_user(username="old-judge", email="judge@example.com")
    organization = Organization.objects.create(name="Judge org", slug="judge-org")
    tournament = Tournament.objects.create(organization=organization, name="Cup", slug="cup")
    stage = Stage.objects.create(tournament=tournament, ord=1, kind="league", name="League")
    match = Match.objects.create(tournament=tournament, stage=stage)
    MatchOfficial.objects.create(match=match, official=user, role="referee")
    session = TokenSession.objects.create(
        user=user,
        refresh_token_hash="a" * 64,
        expires_at=timezone.now() + timedelta(days=1),
    )
    token = signing.dumps(
        {"user_id": user.pk, "session_id": str(session.pk)},
        salt="football-platform.access",
        compress=True,
    )
    response = client.get("/api/v1/me", **bearer(token))
    assert response.status_code == 200
    assert response.json()["roles"]["judge"]["matches"][0]["id"] == match.pk
    assert response.json()["roles"]["organizer"]["enabled"] is False
    user.is_platform_admin = True
    user.save(update_fields=["is_platform_admin"])
    roles = client.get("/api/v1/me", **bearer(token)).json()["roles"]
    assert roles["admin"]["enabled"] is True
    assert roles["organizer"]["organizations"][0]["id"] == organization.pk


def test_registration_requires_contact_and_valid_password(client):
    assert (
        post(client, "register", {"username": "contactless", "password": PASSWORD}).status_code
        == 422
    )
    assert (
        post(
            client,
            "register",
            {"username": "weak", "password": "password", "email": "weak@example.com"},
        ).status_code
        == 422
    )
    assert not User.objects.filter(username__in=["contactless", "weak"]).exists()
