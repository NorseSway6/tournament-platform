class DomainError(Exception):
    """Базовый класс ожидаемого отказа бизнес-операции."""

    code = "conflict"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        problems: list[dict] | None = None,
    ) -> None:
        super().__init__(message)
        if code is not None:
            self.code = code
        self.problems = problems


class BadRequestError(DomainError):
    """Некорректный запрос, который не прошёл проверку бизнес-правил."""

    code = "bad_request"


class UnauthorizedError(DomainError):
    """Запрос не содержит действительных учётных данных."""

    code = "unauthorized"


class ForbiddenError(DomainError):
    """У пользователя нет прав на выполнение операции."""

    code = "forbidden"


class NotFoundError(DomainError):
    """Запрошенный ресурс не существует или недоступен."""

    code = "not_found"


class ConflictError(DomainError):
    """Операция конфликтует с текущим состоянием ресурса."""

    code = "conflict"


class DomainValidationError(DomainError):
    """Данные не прошли предметную валидацию."""

    code = "validation_error"


class ResourceLockedError(DomainError):
    """Ресурс временно заблокирован другой операцией."""

    code = "resource_locked"


class ServiceUnavailableError(DomainError):
    """Зависимость, необходимая для операции, временно недоступна."""

    code = "service_unavailable"
