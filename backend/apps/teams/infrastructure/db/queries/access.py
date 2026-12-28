from apps.teams.models import Team


def has_captain_team(user) -> bool:
    return Team.objects.filter(captain_id=user.pk).exists()
