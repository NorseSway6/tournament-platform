from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from apps.common.errors import DomainValidationError
from apps.discipline.application.public import DisciplineService
from apps.discipline.domain.card_reasons import (
    DEFAULT_ENABLED_REASON_CODES,
    reason_options,
    validate_reason_codes,
)
from apps.discipline.domain.dismissals import SecondCautionPolicy
from apps.matches.infrastructure.db.repository.cards import validate_card_event as validate_card
from apps.matches.models import Match, MatchEvent
from apps.organizations.models import Organization
from apps.registrations.models import EntryPlayer, MatchLineup, MatchLineupPlayer, TournamentEntry
from apps.teams.models import Player, Team
from apps.tournaments.domain.policies import _validate_regulation
from apps.tournaments.models import Stage, Tournament
from bootstrap.container import matches_operations


def validate_card_event(match, event):
    validate_card(match, event, discipline=DisciplineService(SecondCautionPolicy()))


class CardReasonCatalogTests(SimpleTestCase):
    def test_legacy_regulation_enables_standard_reasons(self):
        options = reason_options({}, enabled_only=True)

        self.assertEqual({item["code"] for item in options}, DEFAULT_ENABLED_REASON_CODES)
        self.assertTrue(all(item["enabled"] for item in options))

    def test_regulation_can_disable_reasons_but_keeps_both_card_types_usable(self):
        codes = ["unsporting_behavior", "serious_foul_play"]

        self.assertEqual(validate_reason_codes(codes), codes)
        _validate_regulation({"discipline": {"card_reasons": codes}})

        with self.assertRaises(DomainValidationError):
            _validate_regulation({"discipline": {"card_reasons": ["unsporting_behavior"]}})

    def test_unknown_and_duplicate_reason_codes_are_rejected(self):
        with self.assertRaises(ValueError):
            validate_reason_codes(["unknown_reason"])
        with self.assertRaises(ValueError):
            validate_reason_codes(["unsporting_behavior", "unsporting_behavior"])


class CardEventValidationTests(SimpleTestCase):
    def setUp(self):
        self.match = SimpleNamespace(tournament=SimpleNamespace(regulation={}))
        self.event = {
            "type": "yellow",
            "entry_id": 1,
            "entry_player_id": 2,
            "reason_code": "unsporting_behavior",
            "reason_note": None,
            "period": "first_half",
        }

    @patch("apps.matches.infrastructure.db.repository.cards._voided_event_ids", return_value=set())
    @patch("apps.matches.infrastructure.db.repository.cards.MatchEvent.objects.filter")
    def test_valid_card_event_is_accepted(self, filter_events, _voided_events):
        queryset = MagicMock()
        queryset.exclude.return_value.exists.return_value = False
        filter_events.return_value = queryset

        validate_card_event(self.match, self.event)

    def test_card_requires_a_period_and_reason(self):
        for field in ("period", "reason_code"):
            event = {**self.event}
            event[field] = None
            with self.subTest(field=field), self.assertRaises(DomainValidationError):
                validate_card_event(self.match, event)

    def test_other_reason_requires_a_note(self):
        event = {**self.event, "reason_code": "other", "reason_note": "  "}

        with self.assertRaises(DomainValidationError):
            validate_card_event(self.match, event)

    def test_second_caution_cannot_be_submitted_as_a_manual_red_reason(self):
        event = {
            **self.event,
            "type": "red",
            "reason_code": "second_caution",
            "reason_note": None,
        }

        with self.assertRaises(DomainValidationError):
            validate_card_event(self.match, event)


class SecondCautionProtocolTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username="referee", email="referee@example.com")
        organization = Organization.objects.create(slug="club", name="Club")
        self.tournament = Tournament.objects.create(
            organization=organization,
            slug="league",
            name="League",
            status=Tournament.Status.ONGOING,
        )
        stage = Stage.objects.create(
            tournament=self.tournament,
            ord=1,
            kind=Stage.Kind.LEAGUE,
            name="League",
        )
        home_team = Team.objects.create(name="Home", captain=self.user)
        away_team = Team.objects.create(name="Away", captain=self.user)
        self.home_entry = TournamentEntry.objects.create(
            tournament=self.tournament,
            team=home_team,
            status=TournamentEntry.Status.ACCEPTED,
        )
        away_entry = TournamentEntry.objects.create(
            tournament=self.tournament,
            team=away_team,
            status=TournamentEntry.Status.ACCEPTED,
        )
        player = Player.objects.create(last_name="Player", first_name="Test")
        self.entry_player = EntryPlayer.objects.create(
            entry=self.home_entry,
            player=player,
            number=10,
        )
        self.lease_token = uuid4()
        self.match = Match.objects.create(
            tournament=self.tournament,
            stage=stage,
            home_entry=self.home_entry,
            away_entry=away_entry,
            status=Match.Status.LIVE,
            home_score=0,
            away_score=0,
            lease_token=self.lease_token,
            lease_judge=self.user,
            lease_expires_at=timezone.now() + timedelta(minutes=1),
        )
        self.device_id = uuid4()
        self.client_seq = 0

    def append(
        self,
        event_type,
        *,
        period=None,
        reason_code=None,
        target_event_id=None,
        entry_player=None,
    ):
        self.client_seq += 1
        entry_player = entry_player or self.entry_player
        return matches_operations.append_match_event(
            self.match.id,
            self.user.id,
            {
                "id": uuid4(),
                "device_id": self.device_id,
                "client_seq": self.client_seq,
                "type": event_type,
                "entry_id": entry_player.entry_id if event_type == "yellow" else None,
                "entry_player_id": entry_player.id if event_type == "yellow" else None,
                "related_entry_player_id": None,
                "reason_code": reason_code,
                "reason_note": None,
                "period": period,
                "clock_ms": None,
                "minute": None,
                "second": None,
                "client_created_at": None,
                "target_event_id": target_event_id,
                "needs_review": False,
                "lease_token": self.lease_token,
            },
        )

    def test_second_caution_creates_red_and_voiding_a_caution_voids_red(self):
        first, _ = self.append(
            MatchEvent.Type.YELLOW,
            period=MatchEvent.Period.FIRST_HALF,
            reason_code="unsporting_behavior",
        )
        second, _ = self.append(
            MatchEvent.Type.YELLOW,
            period=MatchEvent.Period.PENALTIES,
            reason_code="dissent",
        )

        dismissal = second["generated_events"][0]
        self.assertEqual(dismissal.type, MatchEvent.Type.RED)
        self.assertEqual(dismissal.card_reason, "second_caution")
        self.assertEqual(dismissal.period, MatchEvent.Period.PENALTIES)
        self.assertEqual(dismissal.derived_from_event_id, second["event"].id)
        self.assertEqual(dismissal.source, MatchEvent.Source.SYSTEM)

        with self.assertRaises(DomainValidationError):
            self.append(
                MatchEvent.Type.YELLOW,
                period=MatchEvent.Period.SECOND_HALF,
                reason_code="delaying_restart",
            )

        _, _ = self.append(MatchEvent.Type.VOID, target_event_id=first["event"].id)
        self.assertTrue(
            MatchEvent.objects.filter(
                match=self.match,
                type=MatchEvent.Type.VOID,
                target_event_id=dismissal.id,
                source=MatchEvent.Source.SYSTEM,
            ).exists()
        )

    def test_card_recipient_must_be_in_the_submitted_match_lineup(self):
        lineup = MatchLineup.objects.create(
            match=self.match,
            entry=self.home_entry,
            status=MatchLineup.Status.ACCEPTED,
        )
        MatchLineupPlayer.objects.create(
            lineup=lineup,
            entry_player=self.entry_player,
            number_snapshot=self.entry_player.number,
        )
        another_player = Player.objects.create(last_name="Other", first_name="Player")
        outside_lineup = EntryPlayer.objects.create(
            entry=self.home_entry,
            player=another_player,
            number=11,
        )

        with self.assertRaises(DomainValidationError):
            self.append(
                MatchEvent.Type.YELLOW,
                period=MatchEvent.Period.FIRST_HALF,
                reason_code="unsporting_behavior",
                entry_player=outside_lineup,
            )
