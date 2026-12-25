"""Django-реализация публичных операций модуля."""

from apps.teams.application.use_cases.captain import TeamUseCases
from apps.teams.infrastructure.db.selectors import public_player, public_team
from apps.teams.infrastructure.db.workflows.captain import list_captain_teams


class DjangoTeamsOperations:
    def __init__(self, use_cases: TeamUseCases):
        self.create_captain_team = use_cases.create_captain_team
        self.transfer_captain_team = use_cases.transfer_captain_team
        self.update_captain_team = use_cases.update_captain_team

    list_captain_teams = staticmethod(list_captain_teams)
    public_player = staticmethod(public_player)
    public_team = staticmethod(public_team)
