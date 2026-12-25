from dataclasses import asdict
from typing import BinaryIO

from apps.identity_access.application.ports.profile import (
    ProfilePhotoWriter,
    ProfileReader,
    RoleContextReader,
)


class ProfileUseCases:
    def __init__(
        self, profiles: ProfileReader, roles: RoleContextReader, photos: ProfilePhotoWriter
    ):
        self.profiles = profiles
        self.roles = roles
        self.photos = photos

    def get_me(self, user_id: int) -> dict:
        profile = self.profiles.profile(user_id)
        teams = self.roles.captain_teams(user_id)
        organizations = self.roles.organizer_organizations(user_id, profile.is_admin)
        matches = self.roles.judge_matches(user_id, profile.is_admin)
        fields = asdict(profile)
        fields.pop("is_admin")
        return {
            "authenticated": True,
            "profile": fields,
            "roles": {
                "captain": {"enabled": bool(teams), "teams": teams},
                "organizer": {"enabled": bool(organizations), "organizations": organizations},
                "judge": {"enabled": bool(matches), "matches": matches},
                "admin": {"enabled": profile.is_admin},
            },
        }

    def set_photo(self, user_id: int, upload: BinaryIO | None) -> str | None:
        return self.photos.set_photo(user_id, upload)
