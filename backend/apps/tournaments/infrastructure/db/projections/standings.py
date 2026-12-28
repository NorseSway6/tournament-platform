from django.db.models import Prefetch

from apps.standings_stats.domain.standings import StandingGroup, StandingStage
from apps.tournaments.models import Group, GroupEntry, Stage


def standing_stages(tournament_id: int) -> list[StandingStage]:
    return [
        StandingStage(
            stage.id,
            stage.name,
            stage.kind,
            [StandingGroup(group.id, group.name) for group in stage.groups.all()],
        )
        for stage in Stage.objects.filter(tournament_id=tournament_id)
        .order_by("ord", "id")
        .prefetch_related(Prefetch("groups", queryset=Group.objects.order_by("ord", "id")))
    ]


def assigned_group_entries(tournament_id: int) -> dict[int, set[int]]:
    result: dict[int, set[int]] = {}
    for group_id, entry_id in GroupEntry.objects.filter(
        group__stage__tournament_id=tournament_id
    ).values_list("group_id", "entry_id"):
        result.setdefault(group_id, set()).add(entry_id)
    return result
