from typing import Any

from apps.common.errors import (
    NotFoundError,
)
from apps.discipline.domain.card_reasons import reason_options
from apps.matches.infrastructure.db.models import Match
from apps.registrations.infrastructure.db.workflows.lineups import APPLIED_LINEUP_STATUSES
from apps.registrations.models import EntryPlayer, MatchLineup
from apps.teams.infrastructure.db.workflows.photos import public_player_photo_url


def _player_display_name(player) -> str:
    """Собирает публичное имя игрока для протокола."""
    return " ".join(
        part for part in (player.last_name, player.first_name, player.middle_name) if part
    )


def _judge_player_payload(
    entry_player, *, number: int, is_starter: bool | None, role: str | None
) -> dict[str, Any]:
    """Формирует игрока состава в едином формате для заявки и ростера."""
    return {
        "entry_player_id": entry_player.id,
        "player_id": entry_player.player_id,
        "name": _player_display_name(entry_player.player),
        "number": number,
        "is_starter": is_starter,
        "role": role,
        "photo_url": public_player_photo_url(entry_player.player),
    }


def get_match_lineups_for_judge(match_id: int) -> dict[str, Any]:
    """Returns both participant entries and their lineups or tournament rosters."""
    match = (
        Match.objects.filter(pk=match_id)
        .select_related("home_entry__team", "away_entry__team", "tournament")
        .first()
    )
    if match is None:
        raise NotFoundError("Match not found")
    lineups = {
        lineup.entry_id: lineup
        for lineup in MatchLineup.objects.filter(match=match).prefetch_related(
            "players__entry_player__player"
        )
    }
    items = []
    for entry in (match.home_entry, match.away_entry):
        if entry is None:
            continue
        lineup = lineups.get(entry.id)
        applied_lineup = (
            lineup if lineup is not None and lineup.status in APPLIED_LINEUP_STATUSES else None
        )
        if applied_lineup is not None:
            players = [
                _judge_player_payload(
                    slot.entry_player,
                    number=slot.number_snapshot,
                    is_starter=slot.is_starter,
                    role=slot.role,
                )
                for slot in applied_lineup.players.all().order_by("number_snapshot", "id")
            ]
        else:
            players = [
                _judge_player_payload(
                    entry_player,
                    number=entry_player.number,
                    is_starter=None,
                    role=None,
                )
                for entry_player in EntryPlayer.objects.filter(
                    entry=entry, status=EntryPlayer.Status.ACTIVE
                )
                .select_related("player")
                .order_by("number", "id")
            ]
        items.append(
            {
                "entry_id": entry.id,
                "team_id": entry.team_id,
                "team_name": entry.team.name,
                "lineup_id": lineup.id if lineup else None,
                "status": lineup.status if lineup else None,
                "comment": lineup.comment if lineup else "",
                "reject_reason": lineup.reject_reason if lineup else "",
                "players": players,
            }
        )
    return {
        "match_id": match.id,
        "items": items,
        "card_reason_options": reason_options(match.tournament.regulation, enabled_only=True),
    }
