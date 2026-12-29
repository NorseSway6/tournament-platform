from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.matches.models import Match, MatchEvent
from apps.organizations.models import Organization
from apps.registrations.models import EntryPlayer, TournamentEntry
from apps.teams.models import Player, Team
from apps.tournaments.models import Stage, Tournament
from bootstrap.container import matches_operations


@pytest.fixture
def protocol_scenario(db):
    scenario = SimpleNamespace()

    def _entry(tournament, name):
        team = Team.objects.create(name=name, captain=scenario.referee)
        return TournamentEntry.objects.create(
            tournament=tournament, team=team, status=TournamentEntry.Status.ACCEPTED
        )

    scenario._entry = _entry

    def _player(entry, name, number):
        player = Player.objects.create(first_name=name, last_name="Player")
        return EntryPlayer.objects.create(entry=entry, player=player, number=number)

    scenario._player = _player

    def append(event_type, *, entry=None, player=None, **fields):
        scenario.client_seq += 1
        payload = {
            "id": uuid4(),
            "device_id": scenario.device_id,
            "client_seq": scenario.client_seq,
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
            "lease_token": scenario.lease_token,
            **fields,
        }
        result, _ = matches_operations.append_match_event(
            scenario.match.id, scenario.referee.id, payload
        )
        return result

    scenario.append = append
    user_model = get_user_model()
    scenario.referee = user_model.objects.create_user(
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
        tournament=tournament, ord=1, kind=Stage.Kind.LEAGUE, name="League"
    )
    scenario.home = scenario._entry(tournament, "Home")
    scenario.away = scenario._entry(tournament, "Away")
    scenario.home_players = [
        scenario._player(scenario.home, f"Home {number}", number) for number in range(1, 4)
    ]
    scenario.away_players = [
        scenario._player(scenario.away, f"Away {number}", number) for number in range(1, 4)
    ]
    scenario.lease_token = uuid4()
    scenario.device_id = uuid4()
    scenario.client_seq = 0
    scenario.match = Match.objects.create(
        tournament=tournament,
        stage=stage,
        home_entry=scenario.home,
        away_entry=scenario.away,
        status=Match.Status.LIVE,
        home_score=0,
        away_score=0,
        lease_token=scenario.lease_token,
        lease_judge=scenario.referee,
        lease_expires_at=timezone.now() + timedelta(minutes=1),
    )
    return scenario
