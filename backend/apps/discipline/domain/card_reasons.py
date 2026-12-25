"""Каталог причин для карт и вспомогательные средства для настройки турниров."""

YELLOW_REASONS = {
    "unsporting_behavior": "Неспортивное поведение",
    "dissent": "Несогласие словом или действием с решением судьи",
    "delaying_restart": "Затягивание возобновления игры",
    "persistent_infringements": "Систематические нарушения",
    "failure_to_respect_distance": "Несоблюдение требуемой дистанции",
    "unauthorized_field_entry_or_exit": "Выход или вход на поле без разрешения судьи",
    "other": "Другое",
}

RED_REASONS = {
    "serious_foul_play": "Серьёзное нарушение правил",
    "violent_conduct": "Агрессивное поведение",
    "denying_goal_or_obvious_goal_scoring_opportunity": (
        "Лишение гола или явной возможности забить гол"
    ),
    "offensive_insulting_or_abusive_language_or_action": (
        "Оскорбительные, обидные или унизительные слова либо действия"
    ),
    "biting_or_spitting": "Укус или плевок в человека",
    "other": "Другое",
}

SECOND_CAUTION_REASON = "second_caution"
SECOND_CAUTION_TITLE = "Второе предупреждение в матче"

DEFAULT_ENABLED_REASON_CODES = frozenset(YELLOW_REASONS) | frozenset(RED_REASONS)
CONFIGURABLE_REASON_CODES = DEFAULT_ENABLED_REASON_CODES


def configured_reason_codes(regulation: dict) -> frozenset[str]:
    """Возвращайте коды причин, используя полный каталог для нормативных требований, действовавших ранее."""
    discipline = regulation.get("discipline", {})
    if not isinstance(discipline, dict) or "card_reasons" not in discipline:
        return DEFAULT_ENABLED_REASON_CODES
    return frozenset(discipline["card_reasons"])


def reason_details(code: str | None) -> dict[str, str] | None:
    """возвращает стабильный код и общедоступную метку для сохраненной причины события."""
    if code is None:
        return None
    if code == SECOND_CAUTION_REASON:
        return {"code": code, "name": SECOND_CAUTION_TITLE}
    title = YELLOW_REASONS.get(code) or RED_REASONS.get(code)
    return {"code": code, "name": title} if title else {"code": code, "name": code}


def reason_options(regulation: dict, *, enabled_only: bool) -> list[dict[str, str | bool]]:
    """Создание API-опции для организаторов турниров и судей матчей."""
    enabled = configured_reason_codes(regulation)
    items = []
    for card_type, reasons in (("yellow", YELLOW_REASONS), ("red", RED_REASONS)):
        for code, name in reasons.items():
            is_enabled = code in enabled
            if enabled_only and not is_enabled:
                continue
            items.append(
                {"card_type": card_type, "code": code, "name": name, "enabled": is_enabled}
            )
    return items


def validate_reason_codes(value: object) -> list[str]:
    """Проверка кодов причин, выбранных для турнира, и сохранение порядка их ввода."""
    if not isinstance(value, list) or any(not isinstance(code, str) for code in value):
        raise ValueError("discipline.card_reasons must be a list of reason codes")
    if len(value) != len(set(value)):
        raise ValueError("discipline.card_reasons must not contain duplicates")
    unsupported = set(value) - CONFIGURABLE_REASON_CODES
    if unsupported:
        raise ValueError("discipline.card_reasons contains an unsupported value")
    enabled = set(value)
    if not enabled.intersection(YELLOW_REASONS):
        raise ValueError("At least one yellow-card reason must remain enabled")
    if not enabled.intersection(RED_REASONS):
        raise ValueError("At least one direct red-card reason must remain enabled")
    return value


def is_reason_enabled(regulation: dict, code: str | None) -> bool:
    """Проверка, что выбираемая причина разрешена регламентом турнира."""
    return code is not None and code in configured_reason_codes(regulation)
