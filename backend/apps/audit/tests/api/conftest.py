import pytest


@pytest.fixture
def correction_api(live_match, event_factory, client, auth_headers):
    event = event_factory()
    response = client.post(
        live_match.events_path, event, content_type="application/json", **live_match.judge_headers
    )
    assert response.status_code == 201
    return (
        f"/api/v1/organizer/matches/{live_match.match.id}/corrections",
        auth_headers(live_match.organizer),
        {"target_event_id": event["id"], "action": "void", "reason": "Incorrect goal"},
    )


@pytest.fixture
def submitted_lineup(live_match, player_factory):
    from apps.registrations.models import MatchLineup, MatchLineupPlayer

    substitute = player_factory(live_match.home, number=12)
    lineup = MatchLineup.objects.create(
        match=live_match.match, entry=live_match.home, status=MatchLineup.Status.SUBMITTED
    )
    MatchLineupPlayer.objects.create(
        lineup=lineup,
        entry_player=live_match.player,
        number_snapshot=live_match.player.number,
        is_starter=True,
        role=MatchLineupPlayer.Role.CAPTAIN,
    )
    MatchLineupPlayer.objects.create(
        lineup=lineup, entry_player=substitute, number_snapshot=substitute.number
    )
    return substitute


@pytest.fixture
def outside_lineup_player(live_match, player_factory, submitted_lineup):
    return player_factory(live_match.home, number=11)
