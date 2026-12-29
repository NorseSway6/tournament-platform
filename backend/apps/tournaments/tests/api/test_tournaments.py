import pytest

pytestmark = pytest.mark.django_db


def test_regulation_replaced_and_frozen(client, regulation_api, tournament_scenario):
    path, headers = regulation_api
    payload = {"regulation": {"standings": {"points_for_win": 4}}}
    response = client.put(path, payload, content_type="application/json", **headers)
    assert response.status_code == 200
    assert response.json()["regulation"] == payload["regulation"]
    tournament = tournament_scenario.tournament
    tournament.refresh_from_db()
    assert tournament.regulation == payload["regulation"]
    tournament.status = "ongoing"
    tournament.save(update_fields=["status"])
    denied = client.put(path, {"regulation": {}}, content_type="application/json", **headers)
    assert denied.status_code == 409
    tournament.refresh_from_db()
    assert tournament.regulation == payload["regulation"]


@pytest.mark.parametrize(
    "payload",
    [
        {"regulation": {"standings": {"points_for_draw": -1}}},
        {"regulation": {"discipline": {"card_reasons": ["unknown"]}}},
    ],
)
def test_invalid_regulation_not_saved(client, regulation_api, tournament_scenario, payload):
    path, headers = regulation_api
    original = tournament_scenario.tournament.regulation
    response = client.put(path, payload, content_type="application/json", **headers)
    assert response.status_code == 422
    tournament_scenario.tournament.refresh_from_db()
    assert tournament_scenario.tournament.regulation == original


def test_public_tournament_list_excludes_private_and_draft(client, tournament_scenario):
    from apps.tournaments.models import Tournament

    for status, visibility, slug in [
        ("registration", "private", "private"),
        ("draft", "public", "draft"),
    ]:
        Tournament.objects.create(
            organization=tournament_scenario.organization,
            name=slug,
            slug=slug,
            status=status,
            visibility=visibility,
        )
    response = client.get("/api/v1/tournaments")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [tournament_scenario.tournament.id]
