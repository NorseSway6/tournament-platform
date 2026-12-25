from apps.teams.models import Team


def list_captain_teams(captain_id: int) -> list[Team]:
    """Возвращает команды капитана вместе с публичными заявками."""
    return list(
        Team.objects.filter(captain_id=captain_id)
        .prefetch_related("entries__tournament")
        .order_by("name", "id")
    )
