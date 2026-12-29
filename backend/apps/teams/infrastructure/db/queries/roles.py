from django.db.models import Prefetch


def captain_teams(user_id: int) -> list[dict]:
    from apps.registrations.models import TournamentEntry
    from apps.teams.models import Team

    teams = []
    for team in (
        Team.objects.filter(captain_id=user_id)
        .prefetch_related(
            Prefetch(
                "entries",
                queryset=TournamentEntry.objects.select_related("tournament").order_by("id"),
            )
        )
        .order_by("name", "id")
    ):
        teams.append(
            {
                "id": team.id,
                "name": team.name,
                "city": team.city,
                "entries": [
                    {
                        "id": entry.id,
                        "tournament_id": entry.tournament_id,
                        "tournament_name": entry.tournament.name,
                        "status": entry.status,
                    }
                    for entry in team.entries.all()
                ],
            }
        )

    return teams
