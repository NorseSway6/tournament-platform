import pytest

from apps.common.errors import DomainValidationError
from apps.matches.models import MatchEvent
from apps.registrations.models import EntryPlayer, MatchLineup, MatchLineupPlayer
from apps.teams.models import Player


@pytest.mark.django_db
def test_second_caution_creates_red_and_voiding_a_caution_voids_red(card_protocol):
    scenario = card_protocol
    first, _ = scenario.append(
        MatchEvent.Type.YELLOW,
        period=MatchEvent.Period.FIRST_HALF,
        reason_code="unsporting_behavior",
    )
    second, _ = scenario.append(
        MatchEvent.Type.YELLOW, period=MatchEvent.Period.PENALTIES, reason_code="dissent"
    )
    dismissal = second["generated_events"][0]
    assert dismissal.type == MatchEvent.Type.RED
    assert dismissal.card_reason == "second_caution"
    assert dismissal.period == MatchEvent.Period.PENALTIES
    assert dismissal.derived_from_event_id == second["event"].id
    assert dismissal.source == MatchEvent.Source.SYSTEM
    with pytest.raises(DomainValidationError):
        scenario.append(
            MatchEvent.Type.YELLOW,
            period=MatchEvent.Period.SECOND_HALF,
            reason_code="delaying_restart",
        )
    _, _ = scenario.append(MatchEvent.Type.VOID, target_event_id=first["event"].id)
    assert MatchEvent.objects.filter(
        match=scenario.match,
        type=MatchEvent.Type.VOID,
        target_event_id=dismissal.id,
        source=MatchEvent.Source.SYSTEM,
    ).exists()


@pytest.mark.django_db
def test_card_recipient_must_be_in_the_submitted_match_lineup(card_protocol):
    scenario = card_protocol
    lineup = MatchLineup.objects.create(
        match=scenario.match, entry=scenario.home_entry, status=MatchLineup.Status.ACCEPTED
    )
    MatchLineupPlayer.objects.create(
        lineup=lineup,
        entry_player=scenario.entry_player,
        number_snapshot=scenario.entry_player.number,
    )
    another_player = Player.objects.create(last_name="Other", first_name="Player")
    outside_lineup = EntryPlayer.objects.create(
        entry=scenario.home_entry, player=another_player, number=11
    )
    with pytest.raises(DomainValidationError):
        scenario.append(
            MatchEvent.Type.YELLOW,
            period=MatchEvent.Period.FIRST_HALF,
            reason_code="unsporting_behavior",
            entry_player=outside_lineup,
        )
