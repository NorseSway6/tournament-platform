from apps.common.errors import DomainValidationError


def normalize_team_name(value: str) -> str:
    name = value.strip()
    if not name:
        raise DomainValidationError("Team name cannot be empty")
    return name
