from apps.teams.infrastructure.db.projections.read import team_record
from apps.teams.models import Team


class DjangoTeamRepository:
    def create(self, captain_id, name, city):
        return team_record(Team.objects.create(captain_id=captain_id, name=name, city=city))

    def by_id(self, team_id, *, lock=False):
        queryset = Team.objects.select_related("captain")
        if lock:
            queryset = queryset.select_for_update().select_related("captain")
        row = queryset.filter(pk=team_id).first()
        return team_record(row) if row else None

    def transfer(self, team_id, captain_id):
        team = Team.objects.get(pk=team_id)
        team.captain_id = captain_id
        team.save(update_fields=["captain", "updated_at"])
        return team_record(team)

    def update(self, team_id, changes):
        team = Team.objects.get(pk=team_id)
        for field, value in changes.items():
            setattr(team, field, value)
        team.save(update_fields=["name", "city", "updated_at"])
        return team_record(team)
