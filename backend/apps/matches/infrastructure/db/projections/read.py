from dataclasses import fields

from apps.matches.application.dto import (
    EntryView,
    EventPlayerView,
    EventView,
    LineupPlayerView,
    MatchCard,
    MatchDetail,
    OrderedView,
    OrganizerMatchView,
    StageView,
    TeamView,
    TournamentView,
    VenueView,
)
from apps.matches.infrastructure.db.models import Match, MatchEvent
from apps.teams.infrastructure.db.repository.photos import public_player_photo_url


def event_player_view(entry_player) -> EventPlayerView | None:
    if entry_player is None:
        return None
    player = entry_player.player
    return EventPlayerView(
        entry_player.id,
        entry_player.player_id,
        " ".join(
            part for part in (player.last_name, player.first_name, player.middle_name) if part
        ),
        entry_player.number,
        public_player_photo_url(player),
    )


def event_view(event: MatchEvent) -> EventView:
    return EventView(
        **{
            field.name: getattr(event, field.name)
            for field in fields(EventView)
            if field.name not in ("player", "assistant", "goalkeeper", "voided")
        },
        player=event_player_view(event.player),
        assistant=event_player_view(event.assistant),
        goalkeeper=event_player_view(event.goalkeeper),
        voided=bool(getattr(event, "voided", False)),
    )


def _entry_view(entry) -> EntryView | None:
    if entry is None:
        return None
    team = entry.team
    return EntryView(entry.id, entry.status, TeamView(team.id, team.name, team.city))


def match_card(row: Match) -> MatchCard:
    tournament, stage = row.tournament, row.stage
    return MatchCard(
        id=row.id,
        tournament=TournamentView(
            tournament.id, tournament.slug, tournament.name, tournament.organization.timezone
        ),
        stage=StageView(stage.id, stage.name, stage.kind, stage.ord),
        round=OrderedView(row.round.id, row.round.name, row.round.ord) if row.round else None,
        group=OrderedView(row.group.id, row.group.name, row.group.ord) if row.group else None,
        home_entry=_entry_view(row.home_entry),
        away_entry=_entry_view(row.away_entry),
        venue=VenueView(row.venue.id, row.venue.name, row.venue.address) if row.venue else None,
        scheduled_at=row.scheduled_at,
        scheduled_end=row.scheduled_end,
        duration_min=row.duration_min,
        status=row.status,
        result_type=row.result_type,
        home_score=row.home_score,
        away_score=row.away_score,
        started_at=row.started_at,
        finished_at=row.finished_at,
        confirmed_at=row.confirmed_at,
    )


def _lineup_players(row: Match, entry_id: int | None) -> list[LineupPlayerView]:
    if entry_id is None:
        return []
    lineup = next((item for item in row.public_lineups if item.entry_id == entry_id), None)
    if lineup is None:
        return []
    return [
        LineupPlayerView(
            slot.entry_player_id,
            slot.entry_player.player_id,
            slot.entry_player.player.first_name,
            slot.entry_player.player.last_name,
            slot.entry_player.player.middle_name,
            slot.number_snapshot,
            slot.is_starter,
            slot.role,
            public_player_photo_url(slot.entry_player.player),
        )
        for slot in lineup.public_players
    ]


def match_detail(row: Match) -> MatchDetail:
    card = match_card(row)
    return MatchDetail(
        **{field.name: getattr(card, field.name) for field in fields(MatchCard)},
        events=[event_view(event) for event in row.public_events],
        home_lineup=_lineup_players(row, row.home_entry_id),
        away_lineup=_lineup_players(row, row.away_entry_id),
    )


def organizer_match_view(row: Match) -> OrganizerMatchView:
    return OrganizerMatchView(
        **{field.name: getattr(row, field.name) for field in fields(OrganizerMatchView)}
    )
