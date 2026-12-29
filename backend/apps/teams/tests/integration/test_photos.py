import pytest

from apps.organizations.models import Organization
from apps.registrations.models import EntryPlayer, TournamentEntry
from apps.teams.models import Player, Team
from apps.tournaments.models import Tournament
from bootstrap.container import profile_use_cases, registrations_operations


@pytest.mark.django_db
def test_user_upload_updates_linked_player_photo_instead_of_user_avatar(photo_scenario, png_upload):
    scenario = photo_scenario
    player = Player.objects.create(first_name="Alex", last_name="Player", user=scenario.user)
    url = profile_use_cases.set_photo(scenario.user.pk, png_upload())
    player.refresh_from_db()
    scenario.user.refresh_from_db()
    assert url
    assert player.photo.name
    assert not scenario.user.avatar.name


@pytest.mark.django_db
def test_unlinked_user_photo_is_saved_on_user(photo_scenario, png_upload):
    scenario = photo_scenario
    url = profile_use_cases.set_photo(scenario.user.pk, png_upload())
    scenario.user.refresh_from_db()
    assert url
    assert scenario.user.avatar.name
    storage = scenario.user.avatar.storage
    old_name = scenario.user.avatar.name
    profile_use_cases.set_photo(scenario.user.pk, None)
    scenario.user.refresh_from_db()
    assert not scenario.user.avatar.name
    assert not storage.exists(old_name)


@pytest.mark.django_db
def test_captain_can_manage_only_unlinked_player_photo(photo_scenario, png_upload):
    scenario = photo_scenario
    player = Player.objects.create(first_name="No", last_name="Account")
    team = Team.objects.create(name="Photo FC", city="Almaty", captain=scenario.user)
    organization = Organization.objects.create(slug="photo-org", name="Photo Org")
    tournament = Tournament.objects.create(
        organization=organization,
        slug="photo-cup",
        name="Photo Cup",
        status=Tournament.Status.REGISTRATION,
        visibility=Tournament.Visibility.PUBLIC,
    )
    entry = TournamentEntry.objects.create(
        tournament=tournament, team=team, status=TournamentEntry.Status.ACCEPTED
    )
    assert Tournament.objects.filter(pk=entry.tournament_id).exists()
    membership = EntryPlayer.objects.create(entry=entry, player=player, number=10)
    assert Tournament.objects.filter(pk=membership.tournament_id).exists()
    url = registrations_operations.update_captain_player_photo(
        scenario.user.pk, entry.pk, membership.pk, png_upload()
    )
    player.refresh_from_db()
    assert url
    assert player.photo.name
    linked_player = Player.objects.create(
        first_name="Linked", last_name="Account", user=scenario.user
    )
    linked_membership = EntryPlayer.objects.create(entry=entry, player=linked_player, number=11)
    with pytest.raises(PermissionError):
        registrations_operations.update_captain_player_photo(
            scenario.user.pk, entry.pk, linked_membership.pk, png_upload()
        )
