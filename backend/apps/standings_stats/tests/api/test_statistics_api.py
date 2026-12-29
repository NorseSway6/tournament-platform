import pytest

from apps.matches.models import MatchEvent
from apps.registrations.models import EntryPlayer
from apps.standings_stats.presentation.api.schemas import MatchStatisticsOut, ScorersOut
from apps.teams.models import Player
from apps.tournaments.models import Tournament
from apps.tournaments.presentation.api.schemas.standings import StandingsOut


@pytest.mark.django_db
def test_existing_statistics_endpoints_keep_their_response_shapes(statistics_scenario):
    scenario = statistics_scenario
    match_response = scenario.client.get(f"/api/v1/matches/{scenario.match.id}/statistics")
    standings_response = scenario.client.get(
        f"/api/v1/tournaments/{scenario.tournament.id}/standings"
    )
    scorers_response = scenario.client.get(f"/api/v1/tournaments/{scenario.tournament.id}/scorers")
    assert match_response.status_code == 200
    assert standings_response.status_code == 200
    assert scorers_response.status_code == 200
    assert match_response.json()["match_id"] == scenario.match.id
    assert "stats" in match_response.json()["home"]
    assert standings_response.json()["tournament_id"] == scenario.tournament.id
    assert "stages" in standings_response.json()
    assert scorers_response.json()["items"] == []
    MatchStatisticsOut.model_validate(match_response.json())
    StandingsOut.model_validate(standings_response.json())
    ScorersOut.model_validate(scorers_response.json())


@pytest.mark.django_db
def test_statistics_routes_keep_public_visibility_checks(statistics_scenario):
    scenario = statistics_scenario
    scenario.tournament.visibility = Tournament.Visibility.PRIVATE
    scenario.tournament.save(update_fields=["visibility"])
    paths = (
        f"/api/v1/matches/{scenario.match.id}/statistics",
        f"/api/v1/tournaments/{scenario.tournament.id}/standings",
        f"/api/v1/tournaments/{scenario.tournament.id}/scorers",
    )
    for path in paths:
        assert scenario.client.get(path).status_code == 404


@pytest.mark.django_db
def test_scorers_count_active_goal_shots_and_skip_voided_shots(statistics_scenario):
    scenario = statistics_scenario
    player = Player.objects.create(first_name="Alex", last_name="Scorer")
    entry_player = EntryPlayer.objects.create(entry=scenario.home, player=player, number=10)
    MatchEvent.objects.create(
        match=scenario.match,
        seq=1,
        type=MatchEvent.Type.SHOT,
        entry=scenario.home,
        player=entry_player,
        period=MatchEvent.Period.FIRST_HALF,
        shot_outcome=MatchEvent.ShotOutcome.GOAL,
        goal_kind=MatchEvent.GoalKind.OPEN_PLAY,
    )
    voided_goal = MatchEvent.objects.create(
        match=scenario.match,
        seq=2,
        type=MatchEvent.Type.SHOT,
        entry=scenario.home,
        player=entry_player,
        period=MatchEvent.Period.SECOND_HALF,
        shot_outcome=MatchEvent.ShotOutcome.GOAL,
        goal_kind=MatchEvent.GoalKind.OPEN_PLAY,
    )
    MatchEvent.objects.create(
        match=scenario.match, seq=3, type=MatchEvent.Type.VOID, target_event=voided_goal
    )
    response = scenario.client.get(f"/api/v1/tournaments/{scenario.tournament.id}/scorers")
    assert response.status_code == 200
    assert response.json()["items"] == [
        {
            "player_id": player.id,
            "player_name": "Scorer Alex",
            "team_id": scenario.home.team_id,
            "team_name": "Home",
            "goals": 1,
        }
    ]


@pytest.mark.django_db
def test_live_statistics_reflect_new_and_voided_goals(client, live_match, event_factory):
    path = f"/api/v1/matches/{live_match.match.id}/statistics"
    assert client.get(path).json()["home"]["stats"]["goals"] == 0
    goal = event_factory()
    response = client.post(
        live_match.events_path, goal, content_type="application/json", **live_match.judge_headers
    )
    assert response.status_code == 201
    stats = client.get(path).json()["home"]["stats"]
    assert (stats["goals"], stats["shots_total"], stats["shots_on_target"]) == (1, 1, 1)
    void = event_factory(
        2,
        type="void",
        entry_id=None,
        entry_player_id=None,
        period=None,
        shot_outcome=None,
        goal_kind=None,
        target_event_id=goal["id"],
    )
    response = client.post(
        live_match.events_path, void, content_type="application/json", **live_match.judge_headers
    )
    assert response.status_code == 201
    stats = client.get(path).json()["home"]["stats"]
    assert (stats["goals"], stats["shots_total"], stats["shots_on_target"]) == (0, 0, 0)
