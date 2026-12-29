from apps.registrations.models import TournamentEntry
from apps.tournaments.application.use_cases.group_assignments import GroupContext
from apps.tournaments.infrastructure.db.projections.read import group_entry
from apps.tournaments.models import Group, GroupEntry


class DjangoGroupAssignmentRepository:
    def group(self, group_id):
        row = (
            Group.objects.filter(pk=group_id)
            .values_list("id", "stage_id", "stage__kind", "stage__tournament_id")
            .first()
        )
        return GroupContext(*row) if row else None

    def accepted(self, tournament_id, entry_ids):
        return set(
            TournamentEntry.objects.filter(
                tournament_id=tournament_id,
                pk__in=entry_ids,
                status=TournamentEntry.Status.ACCEPTED,
            ).values_list("id", flat=True)
        )

    def assigned_elsewhere(self, group, entry_ids):
        return (
            GroupEntry.objects.filter(entry_id__in=entry_ids, group__stage_id=group.stage_id)
            .exclude(group_id=group.id)
            .exists()
        )

    def replace(self, group_id, entry_ids):
        GroupEntry.objects.filter(group_id=group_id).delete()
        GroupEntry.objects.bulk_create(
            [GroupEntry(group_id=group_id, entry_id=entry_id) for entry_id in entry_ids]
        )

    def entries(self, group_id):
        return [
            group_entry(row)
            for row in GroupEntry.objects.filter(group_id=group_id)
            .select_related("entry__team")
            .order_by("entry__team__name", "entry_id")
        ]
