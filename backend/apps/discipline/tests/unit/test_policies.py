import pytest

from apps.common.errors import DomainValidationError
from apps.discipline.domain.policies import validate_reason


def test_card_reason_validation_without_database():
    assert validate_reason(
        {},
        {"type": "yellow", "reason_code": "other", "reason_note": " note ", "period": "first_half"},
    )
    with pytest.raises(DomainValidationError, match="required"):
        validate_reason({}, {"type": "yellow", "reason_code": "other", "period": "first_half"})
