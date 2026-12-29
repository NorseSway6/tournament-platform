from apps.common.cache import cache_public_result


def test_cache_distinguishes_queries_and_reuses_result(rf, local_cache, mocker):
    view = mocker.Mock(side_effect=[{"value": 1}, {"value": 2}])
    cached = cache_public_result(60)(view)
    assert cached(rf.get("/search", {"q": "a"})) == {"value": 1}
    assert cached(rf.get("/search", {"q": "b"})) == {"value": 2}
    assert cached(rf.get("/search", {"q": "a"})) == {"value": 1}
    assert view.call_count == 2
