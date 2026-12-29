import pytest

from apps.organizations.models import Organization, OrganizationMember

pytestmark = pytest.mark.django_db


def test_creation_makes_creator_organizer(client, user_factory, auth_headers):
    user = user_factory()
    response = client.post(
        "/api/v1/organizer/organizations",
        {"name": "New club", "slug": "new-club"},
        content_type="application/json",
        **auth_headers(user),
    )
    assert response.status_code == 201
    assert OrganizationMember.objects.filter(
        organization_id=response.json()["id"], user=user, role="organizer"
    ).exists()
    assert client.get("/api/v1/organizations/new-club").json()["name"] == "New club"


def test_last_organizer_cannot_be_removed(client, organization_api, tournament_scenario):
    path, headers = organization_api
    member = OrganizationMember.objects.get(
        organization=tournament_scenario.organization, user=tournament_scenario.organizer
    )
    response = client.delete(f"{path}/members/{member.id}", **headers)
    assert response.status_code == 409
    assert response.json()["code"] == "last_organizer"
    assert OrganizationMember.objects.filter(pk=member.pk).exists()


def test_organization_scope(client, organization_api, user_factory, auth_headers):
    path, _ = organization_api
    other = user_factory()
    org = Organization.objects.create(name="Other", slug="other")
    OrganizationMember.objects.create(organization=org, user=other, role="organizer")
    assert client.get(f"{path}/members").status_code == 401
    assert client.get(f"{path}/members", **auth_headers(other)).status_code == 403
