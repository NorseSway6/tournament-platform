from typing import Any

from apps.common.errors import DomainValidationError
from apps.discipline.domain.card_reasons import (
    RED_REASONS,
    SECOND_CAUTION_REASON,
    YELLOW_REASONS,
    is_reason_enabled,
)


def validate_reason(regulation: dict, event_data: dict[str, Any]) -> bool:
    event_type = event_data["type"]
    reason_code = event_data.get("reason_code")
    reason_note = (event_data.get("reason_note") or "").strip()
    event_data["reason_note"] = reason_note

    if event_type not in ("yellow", "red"):
        if reason_code is not None or reason_note:
            raise DomainValidationError("Card reason fields are only valid for card events")
        return False

    if event_data.get("period") is None:
        raise DomainValidationError("Card events require period")
    if reason_code is None:
        raise DomainValidationError("Card events require reason_code")
    if event_type == "yellow":
        allowed_reasons = YELLOW_REASONS
    else:
        if reason_code == SECOND_CAUTION_REASON:
            raise DomainValidationError("Second caution dismissal is generated automatically")
        allowed_reasons = RED_REASONS
    if reason_code not in allowed_reasons:
        raise DomainValidationError("reason_code does not apply to this card type")
    if not is_reason_enabled(regulation, reason_code):
        raise DomainValidationError("reason_code is disabled by the tournament regulation")
    if reason_code == "other" and not reason_note:
        raise DomainValidationError("reason_note is required for the other reason")
    if reason_code != "other" and reason_note:
        raise DomainValidationError("reason_note is only valid for the other reason")

    return True
