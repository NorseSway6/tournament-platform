from apps.common.errors import DomainValidationError


def venue_name(value: str) -> str:
    name = value.strip()
    if not name:
        raise DomainValidationError("Venue name cannot be empty")
    return name
