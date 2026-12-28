from apps.matches.infrastructure.db.models import Match
from apps.registrations.application.use_cases.lineups import LineupRecord, Participant
from apps.registrations.models import EntryPlayer, MatchLineup, MatchLineupPlayer
from apps.teams.infrastructure.db.repository.photos import public_player_photo_url


def _lineup_payload(match_id: int, entry_id: int, lineup: MatchLineup | None) -> dict:
    """Собирает состав с заявленными игроками и предзаполненным ростером."""
    slots = {}
    if lineup is not None:
        slots = {
            slot.entry_player_id: slot
            for slot in lineup.players.select_related("entry_player__player").all()
        }
    roster = (
        EntryPlayer.objects.filter(entry_id=entry_id, status=EntryPlayer.Status.ACTIVE)
        .select_related("player")
        .order_by("number", "id")
    )
    players = []
    for entry_player in roster:
        slot = slots.get(entry_player.id)
        players.append(
            {
                "entry_player_id": entry_player.id,
                "player_id": entry_player.player_id,
                "first_name": entry_player.player.first_name,
                "last_name": entry_player.player.last_name,
                "middle_name": entry_player.player.middle_name,
                "number": entry_player.number,
                "is_starter": slot.is_starter if slot else False,
                "role": slot.role if slot else MatchLineupPlayer.Role.PLAYER,
                "selected": slot is not None,
                "photo_url": public_player_photo_url(entry_player.player),
            }
        )
    return {
        "match_id": match_id,
        "entry_id": entry_id,
        "lineup_id": lineup.id if lineup else None,
        "status": lineup.status if lineup else MatchLineup.Status.DRAFT,
        "comment": lineup.comment if lineup else "",
        "players": players,
    }


class DjangoLineupRepository:
    @staticmethod
    def _record(lineup):
        return LineupRecord(
            lineup.id,
            lineup.match_id,
            lineup.entry_id,
            lineup.entry.team.captain_id,
            lineup.match.status,
            lineup.status,
        )

    def participants(self, match_id):
        match = (
            Match.objects.select_related("home_entry__team", "away_entry__team")
            .filter(pk=match_id)
            .first()
        )
        if match is None:
            return None
        return [
            Participant(entry.id, entry.team.captain_id)
            for entry in (match.home_entry, match.away_entry)
            if entry is not None
        ]

    def lock_match_status(self, match_id):
        return Match.objects.select_for_update().get(pk=match_id).status

    def find(self, match_id, entry_id):
        row = (
            MatchLineup.objects.select_related("entry__team", "match")
            .filter(match_id=match_id, entry_id=entry_id)
            .first()
        )
        return self._record(row) if row else None

    def lock_or_create(self, match_id, entry_id):
        row, _ = MatchLineup.objects.select_for_update().get_or_create(
            match_id=match_id, entry_id=entry_id, defaults={"status": MatchLineup.Status.DRAFT}
        )
        return self._record(row)

    def by_id(self, lineup_id, *, lock=False):
        rows = MatchLineup.objects.select_related("match", "entry__team")
        if lock:
            rows = rows.select_for_update(of=("self", "match"))
        row = rows.filter(pk=lineup_id).first()
        return self._record(row) if row else None

    def active_numbers(self, entry_id, ids):
        return dict(
            EntryPlayer.objects.filter(
                id__in=ids, entry_id=entry_id, status=EntryPlayer.Status.ACTIVE
            ).values_list("id", "number")
        )

    def replace_players(self, lineup_id, players, numbers):
        MatchLineupPlayer.objects.filter(lineup_id=lineup_id).delete()
        MatchLineupPlayer.objects.bulk_create(
            [
                MatchLineupPlayer(
                    lineup_id=lineup_id,
                    entry_player_id=item["entry_player_id"],
                    number_snapshot=numbers[item["entry_player_id"]],
                    is_starter=item["is_starter"],
                    role=item["role"],
                )
                for item in players
            ]
        )

    def save_draft(self, lineup_id, comment):
        MatchLineup.objects.filter(pk=lineup_id).update(
            status=MatchLineup.Status.DRAFT, comment=comment, reject_reason=""
        )

    def save_submission(self, lineup_id, status):
        MatchLineup.objects.filter(pk=lineup_id).update(status=status, reject_reason="")

    def slots(self, lineup_id):
        return list(
            MatchLineupPlayer.objects.filter(lineup_id=lineup_id).values_list(
                "is_starter", "role", "entry_player__status"
            )
        )

    def payload(self, match_id, entry_id, lineup_id):
        lineup = MatchLineup.objects.get(pk=lineup_id) if lineup_id is not None else None
        return _lineup_payload(match_id, entry_id, lineup)
