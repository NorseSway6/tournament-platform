from apps.common.errors import DomainValidationError


def validate_changes(changes: dict) -> dict:
    if not changes:
        raise DomainValidationError("At least one field must be provided")
    changes = dict(changes)
    for field, value in changes.items():
        if value is None:
            raise DomainValidationError(f"{field} cannot be null")

    return changes
