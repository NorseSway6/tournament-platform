from apps.search.application.public import SearchUseCase


def test_search_normalizes_query_and_preserves_limit():
    calls = []

    def reader(query, *, limit):
        calls.append((query, limit))
        return {"teams": [], "players": []}

    use_case = SearchUseCase(reader)
    assert use_case.search(" ") == {"teams": [], "players": []}
    assert not calls
    assert use_case.search(" team ") == {"teams": [], "players": []}
    assert calls == [("team", 10)]
