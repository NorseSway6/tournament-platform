from django.db.models import Count, Exists, OuterRef

from apps.matches.infrastructure.db.models import Match, MatchEvent
from apps.standings_stats.domain.snapshots import (
    EntrySnapshot,
    EventSnapshot,
    MatchSnapshot,
    PlayerSnapshot,
)


def _entry(entry):
    return EntrySnapshot(entry.id, entry.team.name) if entry else None


def _player(player):
    if player is None:
        return None
    return PlayerSnapshot(
        player.id,
        player.player_id,
        player.number,
        " ".join(
            part
            for part in (
                player.player.last_name,
                player.player.first_name,
                player.player.middle_name,
            )
            if part
        ),
    )


def load_match_statistics(match_id: int) -> tuple[MatchSnapshot, list[EventSnapshot]]:
    match = Match.objects.select_related("home_entry__team", "away_entry__team").get(pk=match_id)
    voided_ids = set(
        MatchEvent.objects.filter(
            match=match,
            type=MatchEvent.Type.VOID,
            target_event__isnull=False,
        ).values_list("target_event_id", flat=True)
    )
    events = (
        MatchEvent.objects.filter(match=match)
        .exclude(pk__in=voided_ids)
        .select_related(
            "player__player",
            "assistant__player",
            "goalkeeper__player",
        )
        .order_by("seq")
    )

    snapshot = MatchSnapshot(
        match.id,
        match.home_entry_id,
        match.away_entry_id,
        _entry(match.home_entry),
        _entry(match.away_entry),
    )
    items = [
        EventSnapshot(
            id=event.id,
            entry_id=event.entry_id,
            type=event.type,
            shot_outcome=event.shot_outcome,
            player=_player(event.player),
            assistant_id=event.assistant_id,
            assistant=_player(event.assistant),
            goalkeeper=_player(event.goalkeeper),
            linked_event_id=event.linked_event_id,
            restart_kind=event.restart_kind,
            number=event.shootout_number,
            minute=event.minute,
        )
        for event in events
    ]
    return snapshot, items


def scorer_goal_rows(tournament_id: int) -> list[dict]:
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

    return list(rows)


def standing_matches(tournament_id: int):
    from apps.standings_stats.domain.standings import StageMatch

    return [
        StageMatch(home, away, hs, aws, stage, group)
        for home, away, hs, aws, stage, group in Match.objects.filter(
            tournament_id=tournament_id,
            status__in=("confirmed", "technical"),
            home_entry__status="accepted",
            away_entry__status="accepted",
            home_score__isnull=False,
            away_score__isnull=False,
        )
        .order_by("stage__ord", "stage_id", "id")
        .values_list(
            "home_entry_id", "away_entry_id", "home_score", "away_score", "stage_id", "group_id"
        )
    ]


def fixture_group_entries(tournament_id: int) -> dict[int, set[int]]:
    groups: dict[int, set[int]] = {}
    for group_id, home, away in Match.objects.filter(
        tournament_id=tournament_id, group__isnull=False
    ).values_list("group_id", "home_entry_id", "away_entry_id"):
        groups.setdefault(group_id, set()).update(x for x in (home, away) if x is not None)
    return groups
