from django.db.models import Count, Exists, OuterRef, QuerySet

from apps.matches.models import Match, MatchEvent
from apps.teams.models import TournamentEntry
from apps.tournaments.models import Stage, Tournament


def accepted_entries(tournament: Tournament) -> QuerySet[TournamentEntry]:
    """Возвращает принятые заявки турнира с данными команд"""
    return (
        TournamentEntry.objects.filter(
            tournament=tournament,
            status=TournamentEntry.Status.ACCEPTED,
        )
        .select_related("team")
        .order_by("team__name", "team_id", "id")
    )


def completed_stage_matches(tournament: Tournament) -> QuerySet[Match]:
    """Выбирает подтверждённые и технические матчи с результатом для таблиц"""
    return (
        Match.objects.filter(
            tournament=tournament,
            status__in=(Match.Status.CONFIRMED, Match.Status.TECHNICAL),
            home_entry__status=TournamentEntry.Status.ACCEPTED,
            away_entry__status=TournamentEntry.Status.ACCEPTED,
            home_score__isnull=False,
            away_score__isnull=False,
        )
        .select_related("stage", "home_entry__team", "away_entry__team")
        .order_by("stage__ord", "stage_id", "id")
    )


def tournament_stages(tournament: Tournament) -> QuerySet[Stage]:
    """Возвращает этапы турнира в порядке проведения"""
    return tournament.stages.order_by("ord", "id")


def tournament_scorers(tournament_id: int) -> list[dict]:
    """Возвращает бомбардиров по действующим голам из протоколов турнира."""
    voided_events = MatchEvent.objects.filter(
        match_id=OuterRef("match_id"),
        type=MatchEvent.Type.VOID,
        target_event_id=OuterRef("pk"),
    )
    rows = (
        MatchEvent.objects.filter(
            match__tournament_id=tournament_id,
            type=MatchEvent.Type.SHOT,
            shot_outcome=MatchEvent.ShotOutcome.GOAL,
            player__isnull=False,
        )
        .annotate(voided=Exists(voided_events))
        .filter(voided=False)
        .values(
            "player__player_id",
            "player__player__last_name",
            "player__player__first_name",
            "player__player__middle_name",
            "entry__team_id",
            "entry__team__name",
        )
        .annotate(goals=Count("id"))
    )

    scorers: dict[int, dict] = {}
    for row in rows:
        player_id = row["player__player_id"]
        scorer = scorers.get(player_id)
        if scorer is None:
            scorer = {
                "player_id": player_id,
                "player_name": " ".join(
                    part
                    for part in (
                        row["player__player__last_name"],
                        row["player__player__first_name"],
                        row["player__player__middle_name"],
                    )
                    if part
                ),
                "team_id": row["entry__team_id"],
                "team_name": row["entry__team__name"],
                "goals": 0,
            }
            scorers[player_id] = scorer
        scorer["goals"] += row["goals"]

    return sorted(
        scorers.values(),
        key=lambda scorer: (
            -scorer["goals"],
            scorer["player_name"].casefold(),
            scorer["player_id"],
        ),
    )
