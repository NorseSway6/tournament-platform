from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from apps.common.errors import ConflictError, DomainValidationError, ResourceLockedError
from apps.matches.domain.entities import Match, MatchLease, MatchResult
from apps.matches.domain.event_validation import EventValidationContext, MatchEventValidator

NOW = datetime(2026, 12, 26, tzinfo=UTC)


def match() -> Match:
    return Match(
        1,
        "scheduled",
        1,
        2,
        MatchResult(None, None, "played"),
        MatchLease(None, None, None),
        None,
        None,
        None,
    )


def test_match_acquisition_preserves_lease_and_initializes_result():
    state = match()
    token = uuid4()
    state.acquire(5, token, NOW)
    assert state.status == "live"
    assert state.started_at == NOW
    assert state.result.home_score == state.result.away_score == 0
    state.acquire(5, uuid4(), NOW + timedelta(seconds=5))
    assert state.lease.token == token
    assert state.lease.expires_at == NOW + timedelta(seconds=95)
    with pytest.raises(ConflictError, match="active lease"):
        state.acquire(6, uuid4(), NOW)
    with pytest.raises(ResourceLockedError):
        state.lease.require(token, 5, NOW + timedelta(seconds=96))


def test_match_transitions_and_confirmation():
    state = match()
    state.open_lineups()
    state.postpone()
    assert state.status == "postponed"
    state.open_lineups()
    state.acquire(5, uuid4(), NOW)
    state.record_score((2, 1), "finish", NOW)
    assert state.status == "finished"
    state.confirm(NOW)
    assert state.status == "confirmed"
    assert state.result.home_score == 2
    with pytest.raises(ConflictError):
        state.cancel()


def test_penalty_goal_and_assist_are_validated_without_orm():
    validator = MatchEventValidator()
    context = EventValidationContext({1, 2}, {10: 1, 11: 1}, {(1, 10), (1, 11)})
    event = {
        "type": "shot",
        "entry_id": 1,
        "entry_player_id": 10,
        "period": "first_half",
        "shot_outcome": "goal",
        "goal_kind": "open_play",
        "assistant_entry_player_id": 11,
    }
    validator.validate_play(context, event)
    with pytest.raises(DomainValidationError, match="own assistant"):
        validator.validate_play(context, {**event, "assistant_entry_player_id": 10})
    with pytest.raises(DomainValidationError, match="penalty_awarded"):
        validator.validate_play(
            context, {**event, "goal_kind": "penalty", "assistant_entry_player_id": None}
        )


def test_match_access_keeps_judge_and_organizer_scopes_distinct():
    from apps.common.errors import ForbiddenError, NotFoundError
    from apps.identity_access.application.actor import ActorContext
    from apps.matches.application.access import MatchAccess, MatchPermissions

    access = MatchAccess(
        lambda actor, match_id: MatchPermissions(True, False, False) if match_id == 1 else None
    )
    actor = ActorContext(5, False)
    access.require_judge(actor, 1)
    with pytest.raises(ForbiddenError, match="Organizer access"):
        access.require_organizer(actor, 1)
    with pytest.raises(ForbiddenError, match="main referee"):
        access.require_takeover(actor, 1)
    with pytest.raises(NotFoundError):
        access.require_judge(actor, 2)
