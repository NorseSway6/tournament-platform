from apps.tournaments.infrastructure.db.projections.read import tournament_record
from apps.tournaments.models import Tournament


class DjangoTournamentStateRepository:
    def lock(self, tournament_id):
        row = Tournament.objects.select_for_update().filter(pk=tournament_id).first()
        return tournament_record(row) if row else None

    def save_status(self, tournament_id, status):
        row = Tournament.objects.get(pk=tournament_id)
        row.status = status
        row.save(update_fields=["status", "updated_at"])
        return tournament_record(row)

    def save_regulation(self, tournament_id, regulation):
        row = Tournament.objects.get(pk=tournament_id)
        row.regulation = regulation
        row.save(update_fields=["regulation", "updated_at"])
        return tournament_record(row)
