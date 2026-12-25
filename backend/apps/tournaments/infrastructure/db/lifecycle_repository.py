from apps.tournaments.models import Tournament


class DjangoTournamentStateRepository:
    def lock(self, tournament_id: int):
        return Tournament.objects.select_for_update().filter(pk=tournament_id).first()

    def save_status(self, tournament, status: str) -> None:
        tournament.status = status
        tournament.save(update_fields=["status", "updated_at"])

    def save_regulation(self, tournament, regulation: dict) -> None:
        tournament.regulation = regulation
        tournament.save(update_fields=["regulation", "updated_at"])
