from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model

from apps.organizations.models import Organization
from apps.registrations.models import EntryPlayer, TournamentEntry
from apps.teams.models import Player, Team
from apps.tournaments.models import Stage, Tournament


@pytest.fixture
def roster_scenario(db, client):
    scenario = SimpleNamespace()
    scenario.client = client

    def _team_entry(name, tournament):
        user_model = get_user_model()
        username = f"captain-{name.lower().replace(' ', '-')}"
        captain = user_model.objects.create_user(username=username, email=f"{username}@example.com")
        team = Team.objects.create(name=name, city="Almaty", captain=captain)
        return TournamentEntry.objects.create(
            tournament=tournament, team=team, status=TournamentEntry.Status.ACCEPTED
        )

    scenario._team_entry = _team_entry

    def _add_player(entry, *, first_name, last_name, number, status=EntryPlayer.Status.ACTIVE):
        player = Player.objects.create(first_name=first_name, last_name=last_name)
        return EntryPlayer.objects.create(entry=entry, player=player, number=number, status=status)

    scenario._add_player = _add_player
    organization = Organization.objects.create(slug="public-rosters", name="Public Rosters")
    scenario.tournament = Tournament.objects.create(
        organization=organization,
        slug="public-cup",
        name="Public Cup",
        status=Tournament.Status.ONGOING,
        visibility=Tournament.Visibility.PUBLIC,
    )
    scenario.stage = Stage.objects.create(
        tournament=scenario.tournament, ord=1, kind=Stage.Kind.LEAGUE, name="League"
    )
    scenario.home = scenario._team_entry("Home FC", scenario.tournament)
    scenario.away = scenario._team_entry("Away FC", scenario.tournament)
    return scenario


@pytest.fixture
def photo_scenario(user_factory, memory_storage, client):
    return SimpleNamespace(user=user_factory(), client=client)
