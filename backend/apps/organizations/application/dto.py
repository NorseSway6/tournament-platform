from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class OrganizationRecord:
    id: int
    slug: str
    name: str
    description: str
    city: str
    timezone: str
    contacts: dict
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class MemberRecord:
    id: int
    user_id: int
    username: str
    display_name: str
    email: str | None
    role: str
    created_at: datetime
