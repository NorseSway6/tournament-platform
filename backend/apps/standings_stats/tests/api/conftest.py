from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model

from apps.matches.models import Match
from apps.organizations.models import Organization
from apps.registrations.models import TournamentEntry
from apps.teams.models import Team
from apps.tournaments.models import Stage, Tournament


@pytest.fixture
def statistics_scenario(db, client):
    scenario = SimpleNamespace()
    scenario.client = client

    def _entry(name):
        team = Team.objects.create(name=name, captain=scenario.user)
        return TournamentEntry.objects.create(
            tournament=scenario.tournament, team=team, status=TournamentEntry.Status.ACCEPTED
        )

    scenario._entry = _entry
    user_model = get_user_model()
    scenario.user = user_model.objects.create_user(
        username="statistics-api-user", email="statistics-api@example.test"
    )
    organization = Organization.objects.create(slug="statistics-api", name="Statistics API")
    scenario.tournament = Tournament.objects.create(
        organization=organization,
        slug="statistics-api-cup",
        name="Statistics API Cup",
        status=Tournament.Status.ONGOING,
        visibility=Tournament.Visibility.PUBLIC,
    )
    scenario.stage = Stage.objects.create(
        tournament=scenario.tournament, ord=1, kind=Stage.Kind.LEAGUE, name="League"
    )
    scenario.home = scenario._entry("Home")
    scenario.away = scenario._entry("Away")
    scenario.match = Match.objects.create(
        tournament=scenario.tournament,
        stage=scenario.stage,
        home_entry=scenario.home,
        away_entry=scenario.away,
    )
    return scenario
