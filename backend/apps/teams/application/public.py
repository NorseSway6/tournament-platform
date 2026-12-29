"""Интерфейс операций модуля для HTTP и межмодульных потребителей."""

from typing import Protocol

from apps.teams.application.dto import PublicPlayer, PublicTeam, TeamRecord


class TeamsOperations(Protocol):
    def create_captain_team(self, captain_id: int, data: dict) -> TeamRecord: ...

    def list_captain_teams(self, captain_id: int) -> list[TeamRecord]: ...

    def public_player(self, player_id: int) -> PublicPlayer | None: ...

    def public_team(self, team_id: int) -> PublicTeam | None: ...

    def transfer_captain_team(
        self, captain_id: int, team_id: int, identifier: str
    ) -> TeamRecord: ...

    def update_captain_team(self, captain_id: int, team_id: int, changes: dict) -> TeamRecord: ...
