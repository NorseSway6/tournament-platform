import pytest

from apps.search.application.public import SearchUseCase


@pytest.fixture
def search(mocker):
    reader = mocker.Mock(return_value={"teams": [], "players": []})
    return SearchUseCase(reader), reader
