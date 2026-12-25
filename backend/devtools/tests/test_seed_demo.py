from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.matches.models import Match, MatchEvent
from apps.registrations.models import EntryPlayer, MatchLineup, TournamentEntry
from apps.schedule.models import MatchOfficial
from apps.tournaments.models import Stage, Tournament


def assert_demo_protocol(tournament):
    matches = list(Match.objects.filter(tournament=tournament).order_by("id"))
    assert len(matches) == 6
    assert [(match.home_score, match.away_score) for match in matches[:4]] == [
        (2, 1),
        (0, 0),
        (3, 1),
        (1, 0),
    ]
    assert [match.status for match in matches[:4]] == [
        "confirmed",
        "confirmed",
        "confirmed",
        "live",
    ]
    assert MatchEvent.objects.filter(
        match=matches[0], type="red", card_reason="second_caution"
    ).exists()
    assert MatchLineup.objects.filter(match=matches[3], status="accepted").count() == 2
    return matches


@pytest.mark.django_db
def test_seed_demo_initial_repeat_and_reset_preserve_other_tournament(settings):
    settings.DEBUG = True
    call_command("seed_demo", stdout=StringIO())
    tournament = Tournament.objects.get(slug="demo-cup")
    assert TournamentEntry.objects.filter(tournament=tournament).count() == 4
    assert EntryPlayer.objects.filter(tournament=tournament).count() == 28
    assert MatchOfficial.objects.filter(match__tournament=tournament).count() == 6
    matches = assert_demo_protocol(tournament)
    initial_ids = set(
        MatchEvent.objects.filter(match__tournament=tournament).values_list("pk", flat=True)
    )

    call_command("seed_demo", stdout=StringIO())
    assert (
        set(MatchEvent.objects.filter(match__tournament=tournament).values_list("pk", flat=True))
        == initial_ids
    )

    # Посторонний турнир в той же организации не должен очищаться.
    other = Tournament.objects.create(
        organization=tournament.organization, name="Other", slug="other"
    )
    stage = Stage.objects.create(tournament=other, ord=1, kind="league", name="League")
    match = Match.objects.create(tournament=other, stage=stage)
    event = MatchEvent.objects.create(match=match, seq=1, type="note", source="organizer")

    call_command("seed_demo", reset_protocol=True, stdout=StringIO())
    assert MatchEvent.objects.filter(pk=event.pk).exists()
    assert Tournament.objects.filter(pk=other.pk).exists()
    assert [match.id for match in assert_demo_protocol(tournament)] == [
        match.id for match in matches
    ]
    new_ids = set(
        MatchEvent.objects.filter(match__tournament=tournament).values_list("pk", flat=True)
    )
    assert new_ids.isdisjoint(initial_ids)
    assert len(new_ids) == len(initial_ids)


@pytest.mark.django_db
def test_seed_demo_requires_debug_or_force(settings):
    settings.DEBUG = False
    with pytest.raises(CommandError, match="DEBUG"):
        call_command("seed_demo", stdout=StringIO())
    assert not Tournament.objects.filter(slug="demo-cup").exists()
    call_command("seed_demo", force=True, stdout=StringIO())
    assert Tournament.objects.filter(slug="demo-cup").exists()
