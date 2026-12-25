from apps.registrations.models import MatchLineup, TournamentEntry


def entry_tournament_id(entry_id: int) -> int | None:
    return (
        TournamentEntry.objects.filter(pk=entry_id).values_list("tournament_id", flat=True).first()
    )


def lineup_match_id(lineup_id: int) -> int | None:
    return MatchLineup.objects.filter(pk=lineup_id).values_list("match_id", flat=True).first()


def accepted_participants(tournament_id: int) -> dict:
    entries = list(
        TournamentEntry.objects.filter(
            tournament_id=tournament_id, status=TournamentEntry.Status.ACCEPTED
        )
        .select_related("team")
        .order_by("team__name", "team_id", "id")
    )
    return {"items": [entry.team for entry in entries], "total": len(entries)}


def standing_entries(tournament_id: int):
    from apps.standings_stats.domain.standings import StandingEntry

    return [
        StandingEntry(entry_id, team_id, name)
        for entry_id, team_id, name in TournamentEntry.objects.filter(
            tournament_id=tournament_id, status=TournamentEntry.Status.ACCEPTED
        )
        .order_by("team__name", "team_id", "id")
        .values_list("id", "team_id", "team__name")
    ]
