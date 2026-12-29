from datetime import UTC, datetime, timedelta

import pytest

from apps.common.errors import ConflictError, DomainValidationError
from apps.registrations.domain.entities import (
    MatchLineup,
    RegistrationWindow,
    TournamentEntry,
    validate_lineup_members,
)


def test_roster_editing_requires_active_registration_window():
    now = datetime(2026, 12, 26, tzinfo=UTC)
    entry = TournamentEntry(1, "accepted")
    entry.require_roster_editable(RegistrationWindow("registration", now), now)
    with pytest.raises(ConflictError, match="deadline"):
        entry.require_roster_editable(
            RegistrationWindow("registration", now - timedelta(seconds=1)), now
        )


def test_lineup_submission_and_rejection():
    lineup = MatchLineup(1, "draft")
    with pytest.raises(DomainValidationError):
        lineup.submit(["Select at least one starter"])
    lineup.submit([])
    assert lineup.is_applied
    assert lineup.decide("rejected", " Please update ") == "Please update"
    assert not lineup.is_applied
    with pytest.raises(DomainValidationError, match="only once"):
        validate_lineup_members([1, 1], {1})
