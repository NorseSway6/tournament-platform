from django.core.exceptions import ValidationError

from apps.common.db_errors import django_validation_problems
from apps.common.errors import DomainValidationError
from apps.matches.application.scheduling import ScheduleMatchState
from apps.matches.infrastructure.db.models import Match
from apps.matches.infrastructure.db.projections.read import organizer_match_view
from apps.matches.infrastructure.db.queries.lookup import _owned_match
from apps.schedule.domain.planning import MatchSchedule


class DjangoMatchScheduleWriter:
    def lock(self, match_id):
        row = _owned_match(match_id, lock=True)
        return ScheduleMatchState(row.id, row.status, row.tournament.organization_id)

    def create(self, tournament_id, data):
        row = Match(
            tournament_id=tournament_id,
            stage_id=data["stage_id"],
            round_id=data.get("round_id"),
            group_id=data.get("group_id"),
            home_entry_id=data["home_entry_id"],
            away_entry_id=data["away_entry_id"],
            venue_id=data.get("venue_id"),
            scheduled_at=data["scheduled_at"],
            duration_min=data["duration_min"],
            status=Match.Status.SCHEDULED,
        )
        row.scheduled_end = MatchSchedule(row.scheduled_at, row.duration_min).scheduled_end
        try:
            row.full_clean()
            row.save()
        except ValidationError as error:
            raise DomainValidationError(
                "Match validation failed", problems=django_validation_problems(error)
            ) from error
        return organizer_match_view(row)

    def reschedule(self, match_id, changes):
        row = Match.objects.get(pk=match_id)
        if "scheduled_at" in changes:
            row.scheduled_at = changes["scheduled_at"]
        if "venue_id" in changes:
            row.venue_id = changes["venue_id"]
        if row.status == Match.Status.POSTPONED:
            row.status = Match.Status.SCHEDULED
        row.save(update_fields=["scheduled_at", "venue", "status"])
        return organizer_match_view(row)
