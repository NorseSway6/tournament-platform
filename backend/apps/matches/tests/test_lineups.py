from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.common.errors import ConflictError, DomainValidationError
from apps.matches.domain.event_validation import MatchEventValidator
from apps.matches.infrastructure.db.mappers import match_to_domain
from apps.matches.models import Match, MatchEvent
from apps.organizations.models import Organization
from apps.registrations.infrastructure.db.queries.judge_lineups import get_match_lineups_for_judge
from apps.registrations.models import EntryPlayer, MatchLineup, MatchLineupPlayer, TournamentEntry
from apps.teams.models import Player, Team
from apps.tournaments.models import Stage, Tournament
from bootstrap.container import registrations_operations
from bootstrap.modules.matches import protocol_repository


def validate_match_event(match, data):
    context = protocol_repository.validation_context(match_to_domain(match), data)
    MatchEventValidator().validate_play(context, data)
    protocol_repository.validate_card(match.id, data)
    MatchEventValidator().validate_revision(context, data)


class MatchLineupBehaviorTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.captain = user_model.objects.create_user(
            username="captain_home", email="captain_home@example.com"
        )
        away_captain = user_model.objects.create_user(
            username="captain_away", email="captain_away@example.com"
        )
        organization = Organization.objects.create(slug="lineups", name="Lineups")
        self.tournament = Tournament.objects.create(
            organization=organization,
            slug="lineup-league",
            name="Lineup League",
            status=Tournament.Status.ONGOING,
        )
        stage = Stage.objects.create(
            tournament=self.tournament,
            ord=1,
            kind=Stage.Kind.LEAGUE,
            name="League",
        )
        home_team = Team.objects.create(name="Home", captain=self.captain)
        away_team = Team.objects.create(name="Away", captain=away_captain)
        self.home_entry = TournamentEntry.objects.create(
            tournament=self.tournament,
            team=home_team,
            status=TournamentEntry.Status.ACCEPTED,
        )
        self.away_entry = TournamentEntry.objects.create(
            tournament=self.tournament,
            team=away_team,
            status=TournamentEntry.Status.ACCEPTED,
        )
        self.home_players = [self._add_player(self.home_entry, n) for n in (10, 11, 12)]
        self.away_player = self._add_player(self.away_entry, 1)
        self.match = Match.objects.create(
            tournament=self.tournament,
            stage=stage,
            home_entry=self.home_entry,
            away_entry=self.away_entry,
            status=Match.Status.SCHEDULED,
        )

    @staticmethod
    def _add_player(entry, number):
        player = Player.objects.create(last_name=f"Player{number}", first_name="Test")
        return EntryPlayer.objects.create(entry=entry, player=player, number=number)

    def _save_lineup(self, *, status=Match.Status.LINEUPS_OPEN):
        self.match.status = status
        self.match.save(update_fields=["status"])
        return registrations_operations.update_captain_match_lineup(
            self.captain.id,
            self.match.id,
            [
                {
                    "entry_player_id": self.home_players[0].id,
                    "is_starter": True,
                    "role": MatchLineupPlayer.Role.CAPTAIN,
                },
                {
                    "entry_player_id": self.home_players[1].id,
                    "is_starter": False,
                    "role": MatchLineupPlayer.Role.PLAYER,
                },
            ],
        )

    def _shot_event(self, player):
        return {
            "type": MatchEvent.Type.SHOT,
            "entry_id": player.entry_id,
            "entry_player_id": player.id,
            "period": MatchEvent.Period.FIRST_HALF,
            "shot_outcome": MatchEvent.ShotOutcome.OFF_TARGET,
        }

    def test_lineup_cannot_be_saved_before_organizer_opens_submission(self):
        with self.assertRaises(ConflictError):
            self._save_lineup(status=Match.Status.SCHEDULED)
        self.assertFalse(MatchLineup.objects.filter(match=self.match).exists())

    def test_draft_and_rejected_lineups_fall_back_to_active_roster(self):
        for status in (MatchLineup.Status.DRAFT, MatchLineup.Status.REJECTED):
            with self.subTest(status=status):
                MatchLineup.objects.filter(match=self.match).delete()
                lineup = MatchLineup.objects.create(
                    match=self.match,
                    entry=self.home_entry,
                    status=status,
                )
                MatchLineupPlayer.objects.create(
                    lineup=lineup,
                    entry_player=self.home_players[0],
                    number_snapshot=self.home_players[0].number,
                    is_starter=True,
                    role=MatchLineupPlayer.Role.CAPTAIN,
                )

                result = get_match_lineups_for_judge(self.match.id)
                home = next(
                    item for item in result["items"] if item["entry_id"] == self.home_entry.id
                )
                self.assertEqual(home["status"], status)
                self.assertCountEqual(
                    [player["entry_player_id"] for player in home["players"]],
                    [player.id for player in self.home_players],
                )
                self.assertTrue(all(player["is_starter"] is None for player in home["players"]))
                self.assertTrue(all(player["role"] is None for player in home["players"]))
                validate_match_event(self.match, self._shot_event(self.home_players[2]))

    def test_submitted_lineup_limits_protocol_and_judge_to_selected_players(self):
        self._save_lineup()
        registrations_operations.submit_captain_match_lineup(self.captain.id, self.match.id)

        result = get_match_lineups_for_judge(self.match.id)
        home = next(item for item in result["items"] if item["entry_id"] == self.home_entry.id)
        self.assertEqual(
            {player["entry_player_id"] for player in home["players"]},
            {self.home_players[0].id, self.home_players[1].id},
        )
        validate_match_event(self.match, self._shot_event(self.home_players[1]))
        with self.assertRaises(DomainValidationError):
            validate_match_event(self.match, self._shot_event(self.home_players[2]))

    def test_submitted_lineup_remains_valid_after_roster_removal(self):
        self._save_lineup()
        registrations_operations.submit_captain_match_lineup(self.captain.id, self.match.id)
        removed_player = self.home_players[0]
        removed_player.status = EntryPlayer.Status.REMOVED
        removed_player.save(update_fields=["status"])

        result = get_match_lineups_for_judge(self.match.id)
        home = next(item for item in result["items"] if item["entry_id"] == self.home_entry.id)
        self.assertIn(removed_player.id, {player["entry_player_id"] for player in home["players"]})
        validate_match_event(self.match, self._shot_event(removed_player))

    def test_event_eligibility_loads_roster_in_bounded_queries(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        from apps.registrations.infrastructure.db.queries.entries import event_player_eligibility

        self._save_lineup()
        registrations_operations.submit_captain_match_lineup(self.captain.id, self.match.id)
        player_ids = {player.id for player in self.home_players} | {self.away_player.id}
        with CaptureQueriesContext(connection) as queries:
            result = event_player_eligibility(self.match.id, player_ids)
        self.assertLessEqual(len(queries), 3)
        self.assertEqual(len(result.entries), 4)
        self.assertNotIn((self.home_entry.id, self.home_players[2].id), result.eligible)
        self.assertIn((self.away_entry.id, self.away_player.id), result.eligible)
