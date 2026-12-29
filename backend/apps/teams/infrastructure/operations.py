"""Django-реализация публичных операций модуля."""

from apps.teams.application.use_cases.captain import TeamUseCases
from apps.teams.infrastructure.db.projections.read import (
    public_player_view,
    public_team_view,
    team_record,
)
from apps.teams.infrastructure.db.queries.teams import (
    list_captain_teams,
    public_player,
    public_team,
)


class DjangoTeamsOperations:
    def __init__(self, use_cases: TeamUseCases):
        self.create_captain_team = use_cases.create_captain_team
        self.transfer_captain_team = use_cases.transfer_captain_team
        self.update_captain_team = use_cases.update_captain_team

    @staticmethod
    def list_captain_teams(captain_id):
        return [team_record(row) for row in list_captain_teams(captain_id)]

    @staticmethod
    def public_player(player_id):
        row = public_player(player_id)
        return public_player_view(row) if row else None

    @staticmethod
    def public_team(team_id):
        row = public_team(team_id)
        return public_team_view(row) if row else None
