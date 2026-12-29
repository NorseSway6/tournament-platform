from apps.registrations.application.eligibility import PlayerEligibility
from apps.registrations.domain.entities import APPLIED_LINEUP_STATUSES
from apps.registrations.models import EntryPlayer, MatchLineup, MatchLineupPlayer, TournamentEntry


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
    return {
        "items": [
            {"id": entry.team_id, "name": entry.team.name, "city": entry.team.city}
            for entry in entries
        ],
        "total": len(entries),
    }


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


def event_player_eligibility(match_id: int, player_ids: set[int]) -> PlayerEligibility:
    players = list(
        EntryPlayer.objects.filter(pk__in=player_ids).values_list("id", "entry_id", "status")
    )
    entries = {player_id: entry_id for player_id, entry_id, _ in players}
    applied = dict(
        MatchLineup.objects.filter(
            match_id=match_id, entry_id__in=entries.values(), status__in=APPLIED_LINEUP_STATUSES
        ).values_list("entry_id", "id")
    )
    selected = set(
        MatchLineupPlayer.objects.filter(
            lineup_id__in=applied.values(), entry_player_id__in=player_ids
        ).values_list("lineup_id", "entry_player_id")
    )
    eligible = {
        (entry_id, player_id)
        for player_id, entry_id, status in players
        if (
            (applied[entry_id], player_id) in selected
            if entry_id in applied
            else status == "active"
        )
    }
    return PlayerEligibility(entries, eligible)
