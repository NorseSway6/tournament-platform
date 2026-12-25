from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.matches.models import Match, MatchEvent
from apps.organizations.models import Organization
from apps.registrations.models import EntryPlayer, TournamentEntry
from apps.standings_stats.presentation.api.schemas import MatchStatisticsOut, ScorersOut
from apps.teams.models import Player, Team
from apps.tournaments.models import Stage, Tournament
from apps.tournaments.presentation.api.schemas.standings import StandingsOut


class StatisticsApiTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="statistics-api-user", email="statistics-api@example.test"
        )
        organization = Organization.objects.create(slug="statistics-api", name="Statistics API")
        self.tournament = Tournament.objects.create(
            organization=organization,
            slug="statistics-api-cup",
            name="Statistics API Cup",
            status=Tournament.Status.ONGOING,
            visibility=Tournament.Visibility.PUBLIC,
        )
        self.stage = Stage.objects.create(
            tournament=self.tournament,
            ord=1,
            kind=Stage.Kind.LEAGUE,
            name="League",
        )
        self.home = self._entry("Home")
        self.away = self._entry("Away")
        self.match = Match.objects.create(
            tournament=self.tournament,
            stage=self.stage,
            home_entry=self.home,
            away_entry=self.away,
        )

    def _entry(self, name):
        team = Team.objects.create(name=name, captain=self.user)
        return TournamentEntry.objects.create(
            tournament=self.tournament,
            team=team,
            status=TournamentEntry.Status.ACCEPTED,
        )

    def test_existing_statistics_endpoints_keep_their_response_shapes(self):
        match_response = self.client.get(f"/api/v1/matches/{self.match.id}/statistics")
        standings_response = self.client.get(f"/api/v1/tournaments/{self.tournament.id}/standings")
        scorers_response = self.client.get(f"/api/v1/tournaments/{self.tournament.id}/scorers")

        self.assertEqual(match_response.status_code, 200)
        self.assertEqual(standings_response.status_code, 200)
        self.assertEqual(scorers_response.status_code, 200)
        self.assertEqual(match_response.json()["match_id"], self.match.id)
        self.assertIn("stats", match_response.json()["home"])
        self.assertEqual(standings_response.json()["tournament_id"], self.tournament.id)
        self.assertIn("stages", standings_response.json())
        self.assertEqual(scorers_response.json()["items"], [])

        MatchStatisticsOut.model_validate(match_response.json())
        StandingsOut.model_validate(standings_response.json())
        ScorersOut.model_validate(scorers_response.json())

    def test_statistics_routes_keep_public_visibility_checks(self):
        self.tournament.visibility = Tournament.Visibility.PRIVATE
        self.tournament.save(update_fields=["visibility"])

        paths = (
            f"/api/v1/matches/{self.match.id}/statistics",
            f"/api/v1/tournaments/{self.tournament.id}/standings",
            f"/api/v1/tournaments/{self.tournament.id}/scorers",
        )
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_scorers_count_active_goal_shots_and_skip_voided_shots(self):
        player = Player.objects.create(first_name="Alex", last_name="Scorer")
        entry_player = EntryPlayer.objects.create(entry=self.home, player=player, number=10)
        MatchEvent.objects.create(
            match=self.match,
            seq=1,
            type=MatchEvent.Type.SHOT,
            entry=self.home,
            player=entry_player,
            period=MatchEvent.Period.FIRST_HALF,
            shot_outcome=MatchEvent.ShotOutcome.GOAL,
            goal_kind=MatchEvent.GoalKind.OPEN_PLAY,
        )
        voided_goal = MatchEvent.objects.create(
            match=self.match,
            seq=2,
            type=MatchEvent.Type.SHOT,
            entry=self.home,
            player=entry_player,
            period=MatchEvent.Period.SECOND_HALF,
            shot_outcome=MatchEvent.ShotOutcome.GOAL,
            goal_kind=MatchEvent.GoalKind.OPEN_PLAY,
        )
        MatchEvent.objects.create(
            match=self.match,
            seq=3,
            type=MatchEvent.Type.VOID,
            target_event=voided_goal,
        )

        response = self.client.get(f"/api/v1/tournaments/{self.tournament.id}/scorers")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["items"],
            [
                {
                    "player_id": player.id,
                    "player_name": "Scorer Alex",
                    "team_id": self.home.team_id,
                    "team_name": "Home",
                    "goals": 1,
                }
            ],
        )
