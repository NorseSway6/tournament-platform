import pytest

pytestmark = pytest.mark.django_db


def test_search_excludes_private_players(client, searchable_players):
    response = client.get("/api/v1/search", {"q": "Alice"})
    assert response.status_code == 200
    assert [player["id"] for player in response.json()["players"]] == [searchable_players.player_id]


@pytest.mark.parametrize("query", ["", "x" * 101])
def test_search_query_validation(client, query):
    assert client.get("/api/v1/search", {"q": query}).status_code == 422


def test_search_caps_results(client, entry_factory, player_factory):
    entry = entry_factory("Visible club")
    for number in range(1, 13):
        player_factory(entry, number, first_name="Alice")
    response = client.get("/api/v1/search", {"q": "Alice"})
    assert response.status_code == 200
    assert len(response.json()["players"]) == 10
