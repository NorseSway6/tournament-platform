from apps.common.errors import DomainValidationError
from apps.discipline.domain.card_reasons import validate_reason_codes


def _validate_dates(data: dict) -> None:
    """Проверяет порядок дат турнира до сохранения."""
    starts_on = data.get("starts_on")
    ends_on = data.get("ends_on")
    if starts_on and ends_on and ends_on < starts_on:
        raise DomainValidationError("ends_on must be on or after starts_on")


def _validate_regulation(regulation: dict) -> None:
    """Проверяет поддерживаемую сейчас часть регламента таблицы."""
    if not isinstance(regulation, dict):
        raise DomainValidationError("regulation must be an object")
    discipline = regulation.get("discipline")
    if discipline is not None:
        if not isinstance(discipline, dict):
            raise DomainValidationError("regulation.discipline must be an object")
        if "card_reasons" in discipline:
            try:
                validate_reason_codes(discipline["card_reasons"])
            except ValueError as error:
                raise DomainValidationError(str(error)) from error
    standings = regulation.get("standings")
    if standings is None:
        return
    if not isinstance(standings, dict):
        raise DomainValidationError("regulation.standings must be an object")
    for key in ("points_for_win", "points_for_draw", "points_for_loss"):
        if key in standings and (
            not isinstance(standings[key], int)
            or isinstance(standings[key], bool)
            or standings[key] < 0
        ):
            raise DomainValidationError(f"{key} must be a non-negative integer")
    allowed_tie_breakers = {
        "points",
        "goal_difference",
        "goals_for",
        "team_name",
        "team_id",
    }
    tie_breakers = standings.get("tie_breakers")
    if tie_breakers is not None and (
        not isinstance(tie_breakers, list)
        or any(
            not isinstance(item, str) or item not in allowed_tie_breakers for item in tie_breakers
        )
    ):
        raise DomainValidationError("tie_breakers contains an unsupported value")
