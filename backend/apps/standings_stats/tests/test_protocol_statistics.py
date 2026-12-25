from datetime import timedelta
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.common.errors import DomainValidationError
from apps.matches.application.event_data import AppendEventData
from apps.matches.models import Match, MatchEvent
from apps.organizations.models import Organization
from apps.registrations.models import EntryPlayer, TournamentEntry
from apps.teams.models import Player, Team
from apps.tournaments.models import Stage, Tournament
from bootstrap.container import matches_operations, standings_stats_operations


class MatchStatisticsProtocolTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.referee = user_model.objects.create_user(
            username="stats-referee", email="stats-referee@example.test"
        )
        organization = Organization.objects.create(slug="stats-club", name="Stats club")
        tournament = Tournament.objects.create(
            organization=organization,
            slug="stats-league",
            name="Stats league",
            status=Tournament.Status.ONGOING,
        )
        stage = Stage.objects.create(
            tournament=tournament,
            ord=1,
            kind=Stage.Kind.LEAGUE,
            name="League",
        )
        self.home = self._entry(tournament, "Home")
        self.away = self._entry(tournament, "Away")
        self.home_players = [
            self._player(self.home, f"Home {number}", number) for number in range(1, 4)
        ]
        self.away_players = [
            self._player(self.away, f"Away {number}", number) for number in range(1, 4)
        ]
        self.lease_token = uuid4()
        self.device_id = uuid4()
        self.client_seq = 0
        self.match = Match.objects.create(
            tournament=tournament,
            stage=stage,
            home_entry=self.home,
            away_entry=self.away,
            status=Match.Status.LIVE,
            home_score=0,
            away_score=0,
            lease_token=self.lease_token,
            lease_judge=self.referee,
            lease_expires_at=timezone.now() + timedelta(minutes=1),
        )

    def _entry(self, tournament, name):
        team = Team.objects.create(name=name, captain=self.referee)
        return TournamentEntry.objects.create(
            tournament=tournament,
            team=team,
            status=TournamentEntry.Status.ACCEPTED,
        )

    @staticmethod
    def _player(entry, name, number):
        player = Player.objects.create(first_name=name, last_name="Player")
        return EntryPlayer.objects.create(entry=entry, player=player, number=number)

    def append(self, event_type, *, entry=None, player=None, **fields):
        self.client_seq += 1
        payload = {
            "id": uuid4(),
            "device_id": self.device_id,
            "client_seq": self.client_seq,
            "type": event_type,
            "entry_id": entry.id if entry else None,
            "entry_player_id": player.id if player else None,
            "related_entry_player_id": None,
            "reason_code": None,
            "reason_note": None,
            "period": MatchEvent.Period.FIRST_HALF,
            "clock_ms": None,
            "minute": None,
            "second": None,
            "client_created_at": None,
            "target_event_id": None,
            "needs_review": False,
            "lease_token": self.lease_token,
            **fields,
        }
        result, _ = matches_operations.append_match_event(self.match.id, self.referee.id, payload)
        return result

    def test_goal_assist_saves_blocks_and_own_goal_are_aggregated(self):
        self.append(
            MatchEvent.Type.SHOT,
            entry=self.home,
            player=self.home_players[0],
            shot_outcome="goal",
            goal_kind="open_play",
            assistant_entry_player_id=self.home_players[1].id,
        )
        self.append(
            MatchEvent.Type.SHOT,
            entry=self.away,
            player=self.away_players[0],
            shot_outcome="saved",
            goalkeeper_entry_player_id=self.home_players[2].id,
        )
        self.append(
            MatchEvent.Type.SHOT,
            entry=self.away,
            player=self.away_players[1],
            shot_outcome="blocked",
        )
        self.append(MatchEvent.Type.OWN_GOAL, entry=self.away, player=self.away_players[2])

        self.match.refresh_from_db()
        stats = standings_stats_operations.calculate_match_statistics(self.match)

        self.assertEqual((self.match.home_score, self.match.away_score), (2, 0))
        self.assertEqual(stats["home"]["stats"]["goals"], 2)
        self.assertEqual(stats["home"]["stats"]["assists"], 1)
        self.assertEqual(stats["home"]["stats"]["saves"], 1)
        self.assertEqual(stats["away"]["stats"]["own_goals"], 1)
        self.assertEqual(stats["away"]["stats"]["shots_on_target"], 1)
        self.assertEqual(stats["away"]["stats"]["shots_blocked"], 1)

    def test_voiding_penalty_award_also_voids_linked_shot(self):
        award = self.append(MatchEvent.Type.PENALTY_AWARDED, entry=self.home)["event"]
        self.append(
            MatchEvent.Type.SHOT,
            entry=self.home,
            player=self.home_players[0],
            shot_outcome="goal",
            goal_kind="penalty",
            linked_event_id=award.id,
        )

        result = self.append(MatchEvent.Type.VOID, target_event_id=award.id)
        self.match.refresh_from_db()
        stats = standings_stats_operations.calculate_match_statistics(self.match)

        self.assertEqual(self.match.home_score, 0)
        self.assertEqual(stats["home"]["stats"]["shots_total"], 0)
        self.assertEqual(stats["home"]["stats"]["penalties_awarded"], 0)
        self.assertEqual(len(result["generated_events"]), 1)
        self.assertEqual(result["generated_events"][0].type, MatchEvent.Type.VOID)

    def test_shootout_score_is_separate_from_match_score(self):
        self.append(
            MatchEvent.Type.SHOOTOUT_KICK,
            entry=self.home,
            player=self.home_players[0],
            period=MatchEvent.Period.PENALTIES,
            shot_outcome=MatchEvent.ShootoutOutcome.SCORED,
            shootout_number=1,
        )
        self.match.refresh_from_db()
        stats = standings_stats_operations.calculate_match_statistics(self.match)

        self.assertEqual((self.match.home_score, self.match.away_score), (0, 0))
        self.assertEqual((stats["shootout"]["home_score"], stats["shootout"]["away_score"]), (1, 0))

    def test_saved_shot_goalkeeper_must_be_from_opponent(self):
        with self.assertRaises(DomainValidationError):
            self.append(
                MatchEvent.Type.SHOT,
                entry=self.away,
                player=self.away_players[0],
                shot_outcome="saved",
                goalkeeper_entry_player_id=self.away_players[2].id,
            )

    def test_batch_uses_injected_event_scenario_and_rolls_back_invalid_batch(self):
        def event(sequence, kind, **fields):
            return AppendEventData(
                id=uuid4(),
                device_id=self.device_id,
                client_seq=sequence,
                type=kind,
                lease_token=self.lease_token,
                period="first_half",
                entry_id=self.home.id,
                entry_player_id=self.home_players[0].id,
                **fields,
            ).as_payload()

        goal = event(1, "shot", shot_outcome="goal", goal_kind="open_play")
        invalid = event(2, "yellow", reason_code="invalid-reason")
        with self.assertRaises(DomainValidationError):
            matches_operations.append_match_events(
                self.match.id, self.referee.id, [goal, invalid], self.lease_token
            )
        self.assertEqual(MatchEvent.objects.filter(match=self.match).count(), 0)
        self.match.refresh_from_db()
        self.assertEqual(self.match.home_score, 0)
        result, created = matches_operations.append_match_events(
            self.match.id, self.referee.id, [goal], self.lease_token
        )
        self.assertTrue(created)
        self.assertEqual(result["home_score"], 1)
        repeated, created = matches_operations.append_match_events(
            self.match.id, self.referee.id, [goal], self.lease_token
        )
        self.assertFalse(created)
        self.assertEqual(repeated["home_score"], 1)
