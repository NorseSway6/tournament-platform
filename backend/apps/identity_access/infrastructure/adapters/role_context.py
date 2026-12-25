"""Адаптирует проекции других модулей к порту контекста ролей."""

from collections.abc import Callable

from apps.identity_access.application.dto import MatchContext, OrganizationContext, TeamContext


class ModuleRoleContextReader:
    def __init__(
        self,
        teams: Callable[[int], list[TeamContext]],
        organizations: Callable[[int, bool], list[OrganizationContext]],
        matches: Callable[[int, bool], list[MatchContext]],
    ):
        self.teams = teams
        self.organizations = organizations
        self.matches = matches

    def captain_teams(self, user_id: int) -> list[TeamContext]:
        return self.teams(user_id)

    def organizer_organizations(self, user_id: int, is_admin: bool) -> list[OrganizationContext]:
        return self.organizations(user_id, is_admin)

    def judge_matches(self, user_id: int, is_admin: bool) -> list[MatchContext]:
        return self.matches(user_id, is_admin)
