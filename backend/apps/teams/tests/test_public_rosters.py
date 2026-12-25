from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.matches.models import Match
from apps.organizations.models import Organization
from apps.registrations.models import EntryPlayer, MatchLineup, MatchLineupPlayer, TournamentEntry
from apps.teams.models import Player, Team
from apps.tournaments.models import Stage, Tournament


class PublicRosterApiTests(TestCase):
    def setUp(self):
        organization = Organization.objects.create(slug="public-rosters", name="Public Rosters")
        self.tournament = Tournament.objects.create(
            organization=organization,
            slug="public-cup",
            name="Public Cup",
            status=Tournament.Status.ONGOING,
            visibility=Tournament.Visibility.PUBLIC,
        )
        self.stage = Stage.objects.create(
            tournament=self.tournament,
            ord=1,
            kind=Stage.Kind.LEAGUE,
            name="League",
        )
        self.home = self._team_entry("Home FC", self.tournament)
        self.away = self._team_entry("Away FC", self.tournament)

    @staticmethod
    def _team_entry(name, tournament):
        user_model = get_user_model()
        username = f"captain-{name.lower().replace(' ', '-')}"
        captain = user_model.objects.create_user(
            username=username,
            email=f"{username}@example.com",
        )
        team = Team.objects.create(name=name, city="Almaty", captain=captain)
        return TournamentEntry.objects.create(
            tournament=tournament,
            team=team,
            status=TournamentEntry.Status.ACCEPTED,
        )

    @staticmethod
    def _add_player(entry, *, first_name, last_name, number, status=EntryPlayer.Status.ACTIVE):
        player = Player.objects.create(first_name=first_name, last_name=last_name)
        return EntryPlayer.objects.create(
            entry=entry,
            player=player,
            number=number,
            status=status,
        )

    def test_team_card_lists_active_players_grouped_by_public_tournament(self):
        home_player = self._add_player(
            self.home,
            first_name="Alice",
            last_name="Forward",
            number=9,
        )
        self._add_player(
            self.home,
            first_name="Ben",
            last_name="Removed",
            number=10,
            status=EntryPlayer.Status.REMOVED,
        )
        other_tournament = Tournament.objects.create(
            organization=self.tournament.organization,
            slug="second-cup",
            name="Second Cup",
            status=Tournament.Status.REGISTRATION,
            visibility=Tournament.Visibility.PUBLIC,
        )
        other_entry = TournamentEntry.objects.create(
            tournament=other_tournament,
            team=self.home.team,
            status=TournamentEntry.Status.ACCEPTED,
        )
        other_player = self._add_player(
            other_entry,
            first_name="Chris",
            last_name="Midfielder",
            number=7,
        )

        response = self.client.get(f"/api/v1/teams/{self.home.team_id}")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        memberships = {item["id"]: item for item in payload["tournaments"]}
        self.assertEqual(
            [item["id"] for item in memberships[self.tournament.id]["players"]],
            [home_player.player_id],
        )
        self.assertEqual(memberships[self.tournament.id]["players"][0]["number"], 9)
        self.assertEqual(
            memberships[other_tournament.id]["players"][0]["id"], other_player.player_id
        )
        self.assertNotIn("birth_date", memberships[self.tournament.id]["players"][0])

    def test_global_search_returns_public_teams_and_unique_public_players(self):
        player = self._add_player(
            self.home,
            first_name="Alice",
            last_name="Forward",
            number=9,
        )
        hidden_tournament = Tournament.objects.create(
            organization=self.tournament.organization,
            slug="private-cup",
            name="Private Cup",
            status=Tournament.Status.ONGOING,
            visibility=Tournament.Visibility.PRIVATE,
        )
        hidden_entry = self._team_entry("Hidden FC", hidden_tournament)
        self._add_player(
            hidden_entry,
            first_name="Alice",
            last_name="Hidden",
            number=11,
        )

        response = self.client.get("/api/v1/search?q=alice")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["teams"], [])
        self.assertEqual(len(payload["players"]), 1)
        self.assertEqual(payload["players"][0]["id"], player.player_id)
        self.assertEqual(payload["players"][0]["full_name"], "Forward Alice")

        team_response = self.client.get("/api/v1/search?q=home")
        self.assertEqual(team_response.status_code, 200)
        self.assertEqual(
            [item["id"] for item in team_response.json()["teams"]],
            [self.home.team_id],
        )

    def test_match_detail_exposes_only_accepted_match_lineups(self):
        home_player = self._add_player(
            self.home,
            first_name="Alice",
            last_name="Forward",
            number=9,
        )
        away_player = self._add_player(
            self.away,
            first_name="Chris",
            last_name="Keeper",
            number=1,
        )
        match = Match.objects.create(
            tournament=self.tournament,
            stage=self.stage,
            home_entry=self.home,
            away_entry=self.away,
            status=Match.Status.SCHEDULED,
        )
        home_lineup = MatchLineup.objects.create(
            match=match,
            entry=self.home,
            status=MatchLineup.Status.ACCEPTED,
        )
        MatchLineupPlayer.objects.create(
            lineup=home_lineup,
            entry_player=home_player,
            number_snapshot=9,
            is_starter=True,
            role=MatchLineupPlayer.Role.CAPTAIN,
        )
        submitted_lineup = MatchLineup.objects.create(
            match=match,
            entry=self.away,
            status=MatchLineup.Status.SUBMITTED,
        )
        MatchLineupPlayer.objects.create(
            lineup=submitted_lineup,
            entry_player=away_player,
            number_snapshot=1,
            is_starter=True,
        )

        response = self.client.get(f"/api/v1/matches/{match.id}")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["home_lineup"][0]["player_id"], home_player.player_id)
        self.assertEqual(payload["home_lineup"][0]["role"], "captain")
        self.assertEqual(payload["away_lineup"], [])

    def test_nonpublic_match_does_not_expose_lineups(self):
        self._add_player(self.home, first_name="Alice", last_name="Forward", number=9)
        match = Match.objects.create(
            tournament=self.tournament,
            stage=self.stage,
            home_entry=self.home,
            away_entry=self.away,
            status=Match.Status.SCHEDULED,
        )
        self.tournament.visibility = Tournament.Visibility.PRIVATE
        self.tournament.save(update_fields=["visibility"])

        response = self.client.get(f"/api/v1/matches/{match.id}")

        self.assertEqual(response.status_code, 404)
