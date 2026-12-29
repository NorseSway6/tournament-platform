from uuid import uuid4

import pytest

from apps.common.errors import DomainValidationError
from apps.matches.application.event_data import AppendEventData
from apps.matches.models import MatchEvent
from bootstrap.container import matches_operations, standings_stats_operations


@pytest.mark.django_db
def test_goal_assist_saves_blocks_and_own_goal_are_aggregated(protocol_scenario):
    scenario = protocol_scenario
    scenario.append(
        MatchEvent.Type.SHOT,
        entry=scenario.home,
        player=scenario.home_players[0],
        shot_outcome="goal",
        goal_kind="open_play",
        assistant_entry_player_id=scenario.home_players[1].id,
    )
    scenario.append(
        MatchEvent.Type.SHOT,
        entry=scenario.away,
        player=scenario.away_players[0],
        shot_outcome="saved",
        goalkeeper_entry_player_id=scenario.home_players[2].id,
    )
    scenario.append(
        MatchEvent.Type.SHOT,
        entry=scenario.away,
        player=scenario.away_players[1],
        shot_outcome="blocked",
    )
    scenario.append(MatchEvent.Type.OWN_GOAL, entry=scenario.away, player=scenario.away_players[2])
    scenario.match.refresh_from_db()
    stats = standings_stats_operations.calculate_match_statistics(scenario.match)
    assert (scenario.match.home_score, scenario.match.away_score) == (2, 0)
    assert stats["home"]["stats"]["goals"] == 2
    assert stats["home"]["stats"]["assists"] == 1
    assert stats["home"]["stats"]["saves"] == 1
    assert stats["away"]["stats"]["own_goals"] == 1
    assert stats["away"]["stats"]["shots_on_target"] == 1
    assert stats["away"]["stats"]["shots_blocked"] == 1


@pytest.mark.django_db
def test_voiding_penalty_award_also_voids_linked_shot(protocol_scenario):
    scenario = protocol_scenario
    award = scenario.append(MatchEvent.Type.PENALTY_AWARDED, entry=scenario.home)["event"]
    scenario.append(
        MatchEvent.Type.SHOT,
        entry=scenario.home,
        player=scenario.home_players[0],
        shot_outcome="goal",
        goal_kind="penalty",
        linked_event_id=award.id,
    )
    result = scenario.append(MatchEvent.Type.VOID, target_event_id=award.id)
    scenario.match.refresh_from_db()
    stats = standings_stats_operations.calculate_match_statistics(scenario.match)
    assert scenario.match.home_score == 0
    assert stats["home"]["stats"]["shots_total"] == 0
    assert stats["home"]["stats"]["penalties_awarded"] == 0
    assert len(result["generated_events"]) == 1
    assert result["generated_events"][0].type == MatchEvent.Type.VOID


@pytest.mark.django_db
def test_shootout_score_is_separate_from_match_score(protocol_scenario):
    scenario = protocol_scenario
    scenario.append(
        MatchEvent.Type.SHOOTOUT_KICK,
        entry=scenario.home,
        player=scenario.home_players[0],
        period=MatchEvent.Period.PENALTIES,
        shot_outcome=MatchEvent.ShootoutOutcome.SCORED,
        shootout_number=1,
    )
    scenario.match.refresh_from_db()
    stats = standings_stats_operations.calculate_match_statistics(scenario.match)
    assert (scenario.match.home_score, scenario.match.away_score) == (0, 0)
    assert (stats["shootout"]["home_score"], stats["shootout"]["away_score"]) == (1, 0)


@pytest.mark.django_db
def test_saved_shot_goalkeeper_must_be_from_opponent(protocol_scenario):
    scenario = protocol_scenario
    with pytest.raises(DomainValidationError):
        scenario.append(
            MatchEvent.Type.SHOT,
            entry=scenario.away,
            player=scenario.away_players[0],
            shot_outcome="saved",
            goalkeeper_entry_player_id=scenario.away_players[2].id,
        )


@pytest.mark.django_db
def test_batch_uses_injected_event_scenario_and_rolls_back_invalid_batch(protocol_scenario):
    scenario = protocol_scenario

    def event(sequence, kind, **fields):
        return AppendEventData(
            id=uuid4(),
            device_id=scenario.device_id,
            client_seq=sequence,
            type=kind,
            lease_token=scenario.lease_token,
            period="first_half",
            entry_id=scenario.home.id,
            entry_player_id=scenario.home_players[0].id,
            **fields,
        ).as_payload()

    goal = event(1, "shot", shot_outcome="goal", goal_kind="open_play")
    invalid = event(2, "yellow", reason_code="invalid-reason")
    with pytest.raises(DomainValidationError):
        matches_operations.append_match_events(
            scenario.match.id, scenario.referee.id, [goal, invalid], scenario.lease_token
        )
    assert MatchEvent.objects.filter(match=scenario.match).count() == 0
    scenario.match.refresh_from_db()
    assert scenario.match.home_score == 0
    result, created = matches_operations.append_match_events(
        scenario.match.id, scenario.referee.id, [goal], scenario.lease_token
    )
    assert created
    assert result["home_score"] == 1
    repeated, created = matches_operations.append_match_events(
        scenario.match.id, scenario.referee.id, [goal], scenario.lease_token
    )
    assert not created
    assert repeated["home_score"] == 1
