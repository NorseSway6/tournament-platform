from django.db import IntegrityError

from apps.common.errors import ConflictError
from apps.registrations.application.use_cases.entries import CreatedEntry, EntryRecord, EntryTeam
from apps.registrations.domain.entities import RegistrationWindow
from apps.registrations.models import EntryPlayer, TournamentEntry
from apps.teams.infrastructure.db.repository.photos import public_player_photo_url
from apps.teams.models import Team
from apps.tournaments.models import Tournament


class DjangoEntryRepository:
    def window(self, tournament_id):
        row = (
            Tournament.objects.filter(pk=tournament_id)
            .values_list("status", "registration_deadline")
            .first()
        )
        return RegistrationWindow(*row) if row else None

    def team_captain(self, team_id):
        return Team.objects.filter(pk=team_id).values_list("captain_id", flat=True).first()

    def create(self, tournament_id, team_id):
        try:
            row = TournamentEntry.objects.create(tournament_id=tournament_id, team_id=team_id)
        except IntegrityError as error:
            raise ConflictError(
                "This team already has an entry in the tournament", code="entry_exists"
            ) from error
        return CreatedEntry(
            row.id,
            row.tournament_id,
            EntryTeam(row.team_id, row.team.name, row.team.city),
            row.status,
        )

    def entry(self, entry_id, *, lock=False):
        rows = TournamentEntry.objects.select_related("tournament", "team")
        if lock:
            rows = rows.select_for_update()
        row = rows.filter(pk=entry_id).first()
        return (
            EntryRecord(
                row.id,
                row.status,
                row.team.captain_id,
                row.tournament_id,
                RegistrationWindow(row.tournament.status, row.tournament.registration_deadline),
            )
            if row
            else None
        )

    def roster(self, entry_id, *, player_ids=None):
        rows = EntryPlayer.objects.filter(entry_id=entry_id).select_related("player")
        if player_ids is None:
            ordered = list(rows.order_by("number", "id"))
        else:
            by_id = {row.player_id: row for row in rows.filter(player_id__in=player_ids)}
            ordered = [by_id[player_id] for player_id in player_ids]
        return {
            "entry_id": entry_id,
            "players": [
                {
                    "entry_player_id": item.id,
                    "player_id": item.player_id,
                    "first_name": item.player.first_name,
                    "last_name": item.player.last_name,
                    "middle_name": item.player.middle_name,
                    "birth_date": item.player.birth_date,
                    "number": item.number,
                    "status": item.status,
                    "photo_url": public_player_photo_url(item.player),
                }
                for item in ordered
            ],
        }

    def existing_members(self, entry_id, player_ids):
        return set(
            EntryPlayer.objects.filter(entry_id=entry_id, player_id__in=player_ids).values_list(
                "player_id", flat=True
            )
        )

    def has_other_active_entries(self, entry, player_ids):
        return (
            EntryPlayer.objects.filter(
                entry__tournament_id=entry.tournament_id,
                player_id__in=player_ids,
                status=EntryPlayer.Status.ACTIVE,
            )
            .exclude(entry_id=entry.id)
            .exists()
        )

    def deactivate_roster(self, entry_id):
        EntryPlayer.objects.filter(entry_id=entry_id, status=EntryPlayer.Status.ACTIVE).update(
            status=EntryPlayer.Status.REMOVED
        )

    def upsert_player(self, entry_id, player_id, number):
        row = EntryPlayer.objects.filter(entry_id=entry_id, player_id=player_id).first()
        if row is None:
            row = EntryPlayer(entry_id=entry_id, player_id=player_id)
        row.number = number
        row.status = EntryPlayer.Status.ACTIVE
        try:
            row.save()
        except IntegrityError as error:
            raise ConflictError(
                "A player can only be active in one entry per tournament",
                code="player_already_in_tournament",
            ) from error
