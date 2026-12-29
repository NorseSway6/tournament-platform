from typing import Protocol, TypedDict


class TeamSummary(TypedDict):
    id: int
    name: str
    city: str


class PlayerSummary(TypedDict):
    id: int
    full_name: str
    photo_url: str | None


class SearchResult(TypedDict):
    teams: list[TeamSummary]
    players: list[PlayerSummary]


class SearchReader(Protocol):
    def __call__(self, query: str, *, limit: int) -> SearchResult: ...


class SearchUseCase:
    def __init__(self, reader: SearchReader):
        self.reader = reader

    def search(self, query: str, *, limit: int = 10) -> SearchResult:
        term = query.strip()
        if not term:
            return {"teams": [], "players": []}
        return self.reader(term, limit=limit)
