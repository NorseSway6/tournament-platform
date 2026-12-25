from apps.registrations.models import MatchLineup, TournamentEntry


class DjangoDecisionRepository:
    def lock_entry(self, entry_id):
        return (
            TournamentEntry.objects.select_for_update()
            .select_related("tournament")
            .filter(pk=entry_id)
            .first()
        )

    def tournament_status(self, entry):
        return entry.tournament.status

    def save_entry(self, entry, status, comment):
        entry.status = status
        entry.decision_comment = comment
        entry.save(update_fields=["status", "decision_comment"])

    def lineup(self, lineup_id):
        return MatchLineup.objects.select_related("match__tournament").filter(pk=lineup_id).first()

    def save_lineup(self, lineup, status, reason):
        lineup.status = status
        lineup.reject_reason = reason
        lineup.save(update_fields=["status", "reject_reason"])
