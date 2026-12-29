from apps.registrations.application.decision_dto import EntryDecision, LineupDecision
from apps.registrations.models import MatchLineup, TournamentEntry


def _entry(row):
    return EntryDecision(
        row.id,
        row.tournament_id,
        row.team_id,
        row.status,
        row.decision_comment,
        row.tournament.status,
    )


def _lineup(row):
    return LineupDecision(row.id, row.match_id, row.entry_id, row.status, row.reject_reason)


class DjangoDecisionRepository:
    def lock_entry(self, entry_id):
        row = (
            TournamentEntry.objects.select_for_update()
            .select_related("tournament")
            .filter(pk=entry_id)
            .first()
        )
        return _entry(row) if row else None

    def save_entry(self, entry_id, status, comment):
        row = TournamentEntry.objects.select_related("tournament").get(pk=entry_id)
        row.status = status
        row.decision_comment = comment
        row.save(update_fields=["status", "decision_comment"])
        return _entry(row)

    def lineup(self, lineup_id):
        row = MatchLineup.objects.filter(pk=lineup_id).first()
        return _lineup(row) if row else None

    def save_lineup(self, lineup_id, status, reason):
        row = MatchLineup.objects.get(pk=lineup_id)
        row.status = status
        row.reject_reason = reason
        row.save(update_fields=["status", "reject_reason"])
        return _lineup(row)
