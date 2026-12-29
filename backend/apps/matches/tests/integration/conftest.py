from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.matches.models import Match, MatchEvent
from apps.organizations.models import Organization
from apps.registrations.models import EntryPlayer, MatchLineupPlayer, TournamentEntry
from apps.teams.models import Player, Team
from apps.tournaments.models import Stage, Tournament
from bootstrap.container import matches_operations, registrations_operations


@pytest.fixture
def card_protocol(db):
    scenario = SimpleNamespace()

    def append(
        event_type, *, period=None, reason_code=None, target_event_id=None, entry_player=None
    ):
        scenario.client_seq += 1
        entry_player = entry_player or scenario.entry_player
        return matches_operations.append_match_event(
            scenario.match.id,
            scenario.user.id,
            {
                "id": uuid4(),
                "device_id": scenario.device_id,
                "client_seq": scenario.client_seq,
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
                "lease_token": scenario.lease_token,
            },
        )

    scenario.append = append
    user_model = get_user_model()
    scenario.user = user_model.objects.create_user(username="referee", email="referee@example.com")
    organization = Organization.objects.create(slug="club", name="Club")
    scenario.tournament = Tournament.objects.create(
        organization=organization, slug="league", name="League", status=Tournament.Status.ONGOING
    )
    stage = Stage.objects.create(
        tournament=scenario.tournament, ord=1, kind=Stage.Kind.LEAGUE, name="League"
    )
    home_team = Team.objects.create(name="Home", captain=scenario.user)
    away_team = Team.objects.create(name="Away", captain=scenario.user)
    scenario.home_entry = TournamentEntry.objects.create(
        tournament=scenario.tournament, team=home_team, status=TournamentEntry.Status.ACCEPTED
    )
    away_entry = TournamentEntry.objects.create(
        tournament=scenario.tournament, team=away_team, status=TournamentEntry.Status.ACCEPTED
    )
    player = Player.objects.create(last_name="Player", first_name="Test")
    scenario.entry_player = EntryPlayer.objects.create(
        entry=scenario.home_entry, player=player, number=10
    )
    scenario.lease_token = uuid4()
    scenario.match = Match.objects.create(
        tournament=scenario.tournament,
        stage=stage,
        home_entry=scenario.home_entry,
        away_entry=away_entry,
        status=Match.Status.LIVE,
        home_score=0,
        away_score=0,
        lease_token=scenario.lease_token,
        lease_judge=scenario.user,
        lease_expires_at=timezone.now() + timedelta(minutes=1),
    )
    scenario.device_id = uuid4()
    scenario.client_seq = 0
    return scenario


@pytest.fixture
def lineup_scenario(db):
    scenario = SimpleNamespace()

    def _add_player(entry, number):
        player = Player.objects.create(last_name=f"Player{number}", first_name="Test")
        return EntryPlayer.objects.create(entry=entry, player=player, number=number)

    scenario._add_player = _add_player

    def _save_lineup(*, status=Match.Status.LINEUPS_OPEN):
        scenario.match.status = status
        scenario.match.save(update_fields=["status"])
        return registrations_operations.update_captain_match_lineup(
            scenario.captain.id,
            scenario.match.id,
            [
                {
                    "entry_player_id": scenario.home_players[0].id,
                    "is_starter": True,
                    "role": MatchLineupPlayer.Role.CAPTAIN,
                },
                {
                    "entry_player_id": scenario.home_players[1].id,
                    "is_starter": False,
                    "role": MatchLineupPlayer.Role.PLAYER,
                },
            ],
        )

    scenario._save_lineup = _save_lineup

    def _shot_event(player):
        return {
            "type": MatchEvent.Type.SHOT,
            "entry_id": player.entry_id,
            "entry_player_id": player.id,
            "period": MatchEvent.Period.FIRST_HALF,
            "shot_outcome": MatchEvent.ShotOutcome.OFF_TARGET,
        }

    scenario._shot_event = _shot_event
    user_model = get_user_model()
    scenario.captain = user_model.objects.create_user(
        username="captain_home", email="captain_home@example.com"
    )
    away_captain = user_model.objects.create_user(
        username="captain_away", email="captain_away@example.com"
    )
    organization = Organization.objects.create(slug="lineups", name="Lineups")
    scenario.tournament = Tournament.objects.create(
        organization=organization,
        slug="lineup-league",
        name="Lineup League",
        status=Tournament.Status.ONGOING,
    )
    stage = Stage.objects.create(
        tournament=scenario.tournament, ord=1, kind=Stage.Kind.LEAGUE, name="League"
    )
    home_team = Team.objects.create(name="Home", captain=scenario.captain)
    away_team = Team.objects.create(name="Away", captain=away_captain)
    scenario.home_entry = TournamentEntry.objects.create(
        tournament=scenario.tournament, team=home_team, status=TournamentEntry.Status.ACCEPTED
    )
    scenario.away_entry = TournamentEntry.objects.create(
        tournament=scenario.tournament, team=away_team, status=TournamentEntry.Status.ACCEPTED
    )
    scenario.home_players = [scenario._add_player(scenario.home_entry, n) for n in (10, 11, 12)]
    scenario.away_player = scenario._add_player(scenario.away_entry, 1)
    scenario.match = Match.objects.create(
        tournament=scenario.tournament,
        stage=stage,
        home_entry=scenario.home_entry,
        away_entry=scenario.away_entry,
        status=Match.Status.SCHEDULED,
    )
    return scenario
