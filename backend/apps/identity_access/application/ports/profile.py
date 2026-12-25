from typing import BinaryIO, Protocol

from apps.identity_access.application.dto import (
    MatchContext,
    OrganizationContext,
    Profile,
    TeamContext,
)


class ProfileReader(Protocol):
    def profile(self, user_id: int) -> Profile: ...


class RoleContextReader(Protocol):
    def captain_teams(self, user_id: int) -> list[TeamContext]: ...
    def organizer_organizations(
        self, user_id: int, is_admin: bool
    ) -> list[OrganizationContext]: ...
    def judge_matches(self, user_id: int, is_admin: bool) -> list[MatchContext]: ...


class ProfilePhotoWriter(Protocol):
    def set_photo(self, user_id: int, upload: BinaryIO | None) -> str | None: ...
