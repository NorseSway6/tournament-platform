from apps.teams.models import Team


class DjangoTeamRepository:
    def create(self, captain_id, name, city):
        return Team.objects.create(captain_id=captain_id, name=name, city=city)

    def by_id(self, team_id, *, lock=False):
        queryset = Team.objects.all()
        if lock:
            queryset = queryset.select_for_update().select_related("captain")
        return queryset.filter(pk=team_id).first()

    def transfer(self, team, captain_id):
        team.captain_id = captain_id
        team.save(update_fields=["captain", "updated_at"])

    def update(self, team, changes):
        for field, value in changes.items():
            setattr(team, field, value)
        team.save(update_fields=["name", "city", "updated_at"])
