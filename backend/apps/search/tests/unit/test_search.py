import pytest


@pytest.mark.parametrize("query", ["", " ", "\t\n"])
def test_blank_search_avoids_reader(search, query):
    use_case, reader = search
    assert use_case.search(query) == {"teams": [], "players": []}
    reader.assert_not_called()


@pytest.mark.parametrize("query,limit", [(" team ", 10), (" Alice ", 3)])
def test_search_normalizes_query_and_preserves_limit(search, query, limit):
    use_case, reader = search
    assert use_case.search(query, limit=limit) == {"teams": [], "players": []}
    reader.assert_called_once_with(query.strip(), limit=limit)
