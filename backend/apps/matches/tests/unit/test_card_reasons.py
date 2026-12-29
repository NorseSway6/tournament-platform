import pytest

from apps.common.errors import DomainValidationError
from apps.discipline.domain.card_reasons import (
    DEFAULT_ENABLED_REASON_CODES,
    reason_options,
    validate_reason_codes,
)
from apps.discipline.domain.policies import validate_reason
from apps.tournaments.domain.policies import _validate_regulation


def test_legacy_regulation_enables_standard_reasons():
    options = reason_options({}, enabled_only=True)
    assert {item["code"] for item in options} == DEFAULT_ENABLED_REASON_CODES
    assert all(item["enabled"] for item in options)


def test_regulation_can_disable_reasons_but_keeps_both_card_types_usable():
    codes = ["unsporting_behavior", "serious_foul_play"]
    assert validate_reason_codes(codes) == codes
    _validate_regulation({"discipline": {"card_reasons": codes}})
    with pytest.raises(DomainValidationError):
        _validate_regulation({"discipline": {"card_reasons": ["unsporting_behavior"]}})


def test_unknown_and_duplicate_reason_codes_are_rejected():
    with pytest.raises(ValueError):
        validate_reason_codes(["unknown_reason"])
    with pytest.raises(ValueError):
        validate_reason_codes(["unsporting_behavior", "unsporting_behavior"])


def test_valid_card_event_is_accepted(card_event):
    assert validate_reason({}, card_event)


@pytest.mark.parametrize("field", ["period", "reason_code"])
def test_card_requires_a_period_and_reason(card_event, field):
    with pytest.raises(DomainValidationError):
        validate_reason({}, {**card_event, field: None})


def test_other_reason_requires_a_note(card_event):
    event = {**card_event, "reason_code": "other", "reason_note": "  "}
    with pytest.raises(DomainValidationError):
        validate_reason({}, event)


def test_second_caution_cannot_be_submitted_as_a_manual_red_reason(card_event):
    event = {**card_event, "type": "red", "reason_code": "second_caution", "reason_note": None}
    with pytest.raises(DomainValidationError):
        validate_reason({}, event)
