from apps.search.application.public import SearchResult
from apps.teams.infrastructure.db.queries.teams import public_search
from apps.teams.infrastructure.db.repository.photos import public_player_photo_url


def search_projection(query: str, *, limit: int) -> SearchResult:
    rows = public_search(query, limit=limit)
    return {
        "teams": [{"id": team.id, "name": team.name, "city": team.city} for team in rows["teams"]],
        "players": [
            {
                "id": player.id,
                "full_name": " ".join(
                    part
                    for part in (player.last_name, player.first_name, player.middle_name)
                    if part
                ),
                "photo_url": public_player_photo_url(player),
            }
            for player in rows["players"]
        ],
    }
