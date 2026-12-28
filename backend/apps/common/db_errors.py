from django.core.exceptions import ValidationError as DjangoValidationError


def django_validation_problems(
    error: DjangoValidationError, location: tuple[str | int, ...] = ("body",)
) -> list[dict]:
    """Приводит результаты валидации модели Django к стандартному формату ошибок ErrorOut."""
    if hasattr(error, "error_dict"):
        field_errors = error.error_dict.items()
    else:
        field_errors = ((None, error.error_list),)
    problems = []
    for field, errors in field_errors:
        for item in errors:
            for message in item.messages:
                problems.append(
                    {
                        "location": [*location, *([field] if field else [])],
                        "message": message,
                        "code": item.code or "invalid",
                    }
                )
    return problems
