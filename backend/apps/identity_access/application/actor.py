from dataclasses import dataclass


@dataclass(frozen=True)
class ActorContext:
    user_id: int
    is_platform_admin: bool
