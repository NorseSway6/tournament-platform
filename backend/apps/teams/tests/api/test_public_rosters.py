import pytest

from apps.matches.models import Match
from apps.registrations.models import EntryPlayer, MatchLineup, MatchLineupPlayer, TournamentEntry
from apps.tournaments.models import Tournament


@pytest.mark.django_db
def test_team_card_lists_active_players_grouped_by_public_tournament(roster_scenario):
    scenario = roster_scenario
    home_player = scenario._add_player(
        scenario.home, first_name="Alice", last_name="Forward", number=9
    )
    scenario._add_player(
        scenario.home,
        first_name="Ben",
        last_name="Removed",
        number=10,
        status=EntryPlayer.Status.REMOVED,
    )
    other_tournament = Tournament.objects.create(
        organization=scenario.tournament.organization,
        slug="second-cup",
        name="Second Cup",
        status=Tournament.Status.REGISTRATION,
        visibility=Tournament.Visibility.PUBLIC,
    )
    other_entry = TournamentEntry.objects.create(
        tournament=other_tournament, team=scenario.home.team, status=TournamentEntry.Status.ACCEPTED
    )
    other_player = scenario._add_player(
        other_entry, first_name="Chris", last_name="Midfielder", number=7
    )
    response = scenario.client.get(f"/api/v1/teams/{scenario.home.team_id}")
    assert response.status_code == 200
    payload = response.json()
    memberships = {item["id"]: item for item in payload["tournaments"]}
    assert [item["id"] for item in memberships[scenario.tournament.id]["players"]] == [
        home_player.player_id
    ]
    assert memberships[scenario.tournament.id]["players"][0]["number"] == 9
    assert memberships[other_tournament.id]["players"][0]["id"] == other_player.player_id
    assert "birth_date" not in memberships[scenario.tournament.id]["players"][0]


@pytest.mark.django_db
def test_global_search_returns_public_teams_and_unique_public_players(roster_scenario):
    scenario = roster_scenario
    player = scenario._add_player(scenario.home, first_name="Alice", last_name="Forward", number=9)
    hidden_tournament = Tournament.objects.create(
        organization=scenario.tournament.organization,
        slug="private-cup",
        name="Private Cup",
        status=Tournament.Status.ONGOING,
        visibility=Tournament.Visibility.PRIVATE,
    )
    hidden_entry = scenario._team_entry("Hidden FC", hidden_tournament)
    scenario._add_player(hidden_entry, first_name="Alice", last_name="Hidden", number=11)
    response = scenario.client.get("/api/v1/search?q=alice")
    assert response.status_code == 200
    payload = response.json()
    assert payload["teams"] == []
    assert len(payload["players"]) == 1
    assert payload["players"][0]["id"] == player.player_id
    assert payload["players"][0]["full_name"] == "Forward Alice"
    team_response = scenario.client.get("/api/v1/search?q=home")
    assert team_response.status_code == 200
    assert [item["id"] for item in team_response.json()["teams"]] == [scenario.home.team_id]


@pytest.mark.django_db
def test_match_detail_exposes_only_accepted_match_lineups(roster_scenario):
    scenario = roster_scenario
    home_player = scenario._add_player(
        scenario.home, first_name="Alice", last_name="Forward", number=9
    )
    away_player = scenario._add_player(
        scenario.away, first_name="Chris", last_name="Keeper", number=1
    )
    match = Match.objects.create(
        tournament=scenario.tournament,
        stage=scenario.stage,
        home_entry=scenario.home,
        away_entry=scenario.away,
        status=Match.Status.SCHEDULED,
    )
    home_lineup = MatchLineup.objects.create(
        match=match, entry=scenario.home, status=MatchLineup.Status.ACCEPTED
    )
    MatchLineupPlayer.objects.create(
        lineup=home_lineup,
        entry_player=home_player,
        number_snapshot=9,
        is_starter=True,
        role=MatchLineupPlayer.Role.CAPTAIN,
    )
    submitted_lineup = MatchLineup.objects.create(
        match=match, entry=scenario.away, status=MatchLineup.Status.SUBMITTED
    )
    MatchLineupPlayer.objects.create(
        lineup=submitted_lineup, entry_player=away_player, number_snapshot=1, is_starter=True
    )
    response = scenario.client.get(f"/api/v1/matches/{match.id}")
    assert response.status_code == 200
    payload = response.json()
    assert payload["home_lineup"][0]["player_id"] == home_player.player_id
    assert payload["home_lineup"][0]["role"] == "captain"
    assert payload["away_lineup"] == []


@pytest.mark.django_db
def test_nonpublic_match_does_not_expose_lineups(roster_scenario):
    scenario = roster_scenario
    scenario._add_player(scenario.home, first_name="Alice", last_name="Forward", number=9)
    match = Match.objects.create(
        tournament=scenario.tournament,
        stage=scenario.stage,
        home_entry=scenario.home,
        away_entry=scenario.away,
        status=Match.Status.SCHEDULED,
    )
    scenario.tournament.visibility = Tournament.Visibility.PRIVATE
    scenario.tournament.save(update_fields=["visibility"])
    response = scenario.client.get(f"/api/v1/matches/{match.id}")
    assert response.status_code == 404
