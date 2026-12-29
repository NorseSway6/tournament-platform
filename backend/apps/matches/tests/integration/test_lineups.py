from collections import Counter

import pytest

from apps.common.errors import ConflictError, DomainValidationError
from apps.matches.domain.event_validation import MatchEventValidator
from apps.matches.infrastructure.db.mappers import match_to_domain
from apps.matches.models import Match
from apps.registrations.infrastructure.db.queries.judge_lineups import get_match_lineups_for_judge
from apps.registrations.models import EntryPlayer, MatchLineup, MatchLineupPlayer
from bootstrap.container import registrations_operations
from bootstrap.modules.matches import protocol_repository


def validate_match_event(match, data):
    context = protocol_repository.validation_context(match_to_domain(match), data)
    MatchEventValidator().validate_play(context, data)
    protocol_repository.validate_card(match.id, data)
    MatchEventValidator().validate_revision(context, data)


@pytest.mark.django_db
def test_lineup_cannot_be_saved_before_organizer_opens_submission(lineup_scenario):
    scenario = lineup_scenario
    with pytest.raises(ConflictError):
        scenario._save_lineup(status=Match.Status.SCHEDULED)
    assert not MatchLineup.objects.filter(match=scenario.match).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("status", [MatchLineup.Status.DRAFT, MatchLineup.Status.REJECTED])
def test_draft_and_rejected_lineups_fall_back_to_active_roster(lineup_scenario, status):
    scenario = lineup_scenario
    lineup = MatchLineup.objects.create(
        match=scenario.match, entry=scenario.home_entry, status=status
    )
    MatchLineupPlayer.objects.create(
        lineup=lineup,
        entry_player=scenario.home_players[0],
        number_snapshot=scenario.home_players[0].number,
        is_starter=True,
        role=MatchLineupPlayer.Role.CAPTAIN,
    )
    result = get_match_lineups_for_judge(scenario.match.id)
    home = next(item for item in result["items"] if item["entry_id"] == scenario.home_entry.id)
    assert home["status"] == status
    assert Counter([player["entry_player_id"] for player in home["players"]]) == Counter(
        [player.id for player in scenario.home_players]
    )
    assert all(player["is_starter"] is None for player in home["players"])
    assert all(player["role"] is None for player in home["players"])
    validate_match_event(scenario.match, scenario._shot_event(scenario.home_players[2]))


@pytest.mark.django_db
def test_submitted_lineup_limits_protocol_and_judge_to_selected_players(lineup_scenario):
    scenario = lineup_scenario
    scenario._save_lineup()
    registrations_operations.submit_captain_match_lineup(scenario.captain.id, scenario.match.id)
    result = get_match_lineups_for_judge(scenario.match.id)
    home = next(item for item in result["items"] if item["entry_id"] == scenario.home_entry.id)
    assert {player["entry_player_id"] for player in home["players"]} == {
        scenario.home_players[0].id,
        scenario.home_players[1].id,
    }
    validate_match_event(scenario.match, scenario._shot_event(scenario.home_players[1]))
    with pytest.raises(DomainValidationError):
        validate_match_event(scenario.match, scenario._shot_event(scenario.home_players[2]))


@pytest.mark.django_db
def test_submitted_lineup_remains_valid_after_roster_removal(lineup_scenario):
    scenario = lineup_scenario
    scenario._save_lineup()
    registrations_operations.submit_captain_match_lineup(scenario.captain.id, scenario.match.id)
    removed_player = scenario.home_players[0]
    removed_player.status = EntryPlayer.Status.REMOVED
    removed_player.save(update_fields=["status"])
    result = get_match_lineups_for_judge(scenario.match.id)
    home = next(item for item in result["items"] if item["entry_id"] == scenario.home_entry.id)
    assert removed_player.id in {player["entry_player_id"] for player in home["players"]}
    validate_match_event(scenario.match, scenario._shot_event(removed_player))


@pytest.mark.django_db
def test_event_eligibility_loads_roster_in_bounded_queries(lineup_scenario):
    scenario = lineup_scenario
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    from apps.registrations.infrastructure.db.queries.entries import event_player_eligibility

    scenario._save_lineup()
    registrations_operations.submit_captain_match_lineup(scenario.captain.id, scenario.match.id)
    player_ids = {player.id for player in scenario.home_players} | {scenario.away_player.id}
    with CaptureQueriesContext(connection) as queries:
        result = event_player_eligibility(scenario.match.id, player_ids)
    assert len(queries) <= 3
    assert len(result.entries) == 4
    assert (scenario.home_entry.id, scenario.home_players[2].id) not in result.eligible
    assert (scenario.away_entry.id, scenario.away_player.id) in result.eligible
