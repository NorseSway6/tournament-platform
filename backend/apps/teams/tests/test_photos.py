from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart
from PIL import Image

from apps.media_assets.infrastructure.adapters.images import normalize_avatar
from apps.organizations.models import Organization
from apps.registrations.models import EntryPlayer, TournamentEntry
from apps.teams.models import Player, Team
from apps.tournaments.models import Tournament
from bootstrap.container import auth_use_cases, profile_use_cases, registrations_operations

TEST_STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


def png_upload(*, size=(800, 600), name="avatar.png"):
    stream = BytesIO()
    Image.new("RGB", size, "blue").save(stream, format="PNG")
    return SimpleUploadedFile(name, stream.getvalue(), content_type="image/png")


@override_settings(STORAGES=TEST_STORAGES)
class ProfilePhotoTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="photo-user", email="photo-user@example.com"
        )

    def test_normalizes_upload_and_removes_image_metadata(self):
        content, extension = normalize_avatar(png_upload())
        with Image.open(content) as image:
            self.assertEqual(image.size, (512, 384))
            self.assertEqual(image.format, "PNG")
            self.assertEqual(extension, "png")
            self.assertFalse(image.info.get("exif"))

    def test_user_upload_updates_linked_player_photo_instead_of_user_avatar(self):
        player = Player.objects.create(first_name="Alex", last_name="Player", user=self.user)

        url = profile_use_cases.set_photo(self.user.pk, png_upload())

        player.refresh_from_db()
        self.user.refresh_from_db()
        self.assertTrue(url)
        self.assertTrue(player.photo.name)
        self.assertFalse(self.user.avatar.name)

    def test_unlinked_user_photo_is_saved_on_user(self):
        url = profile_use_cases.set_photo(self.user.pk, png_upload())

        self.user.refresh_from_db()
        self.assertTrue(url)
        self.assertTrue(self.user.avatar.name)

        storage = self.user.avatar.storage
        old_name = self.user.avatar.name
        profile_use_cases.set_photo(self.user.pk, None)

        self.user.refresh_from_db()
        self.assertFalse(self.user.avatar.name)
        self.assertFalse(storage.exists(old_name))

    def test_me_endpoint_returns_private_profile_photo_url(self):
        profile_use_cases.set_photo(self.user.pk, png_upload())
        tokens = auth_use_cases.create_token_pair(self.user)

        response = self.client.get(
            "/api/v1/me",
            HTTP_AUTHORIZATION=f"Bearer {tokens['access_token']}",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["profile"]["avatar_url"])

    def test_put_avatar_endpoint_accepts_multipart_file(self):
        tokens = auth_use_cases.create_token_pair(self.user)
        body = encode_multipart(BOUNDARY, {"file": png_upload()})

        response = self.client.put(
            "/api/v1/me/avatar",
            body,
            content_type=MULTIPART_CONTENT,
            HTTP_AUTHORIZATION=f"Bearer {tokens['access_token']}",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["photo_url"])

    def test_public_player_endpoint_returns_photo_url(self):
        organization = Organization.objects.create(slug="public-photo-org", name="Photo Org")
        tournament = Tournament.objects.create(
            organization=organization,
            slug="public-photo-cup",
            name="Photo Cup",
            status=Tournament.Status.ONGOING,
            visibility=Tournament.Visibility.PUBLIC,
        )
        team = Team.objects.create(name="Public Photo FC", city="Almaty", captain=self.user)
        entry = TournamentEntry.objects.create(
            tournament=tournament, team=team, status=TournamentEntry.Status.ACCEPTED
        )
        player = Player.objects.create(first_name="Alex", last_name="Public")
        EntryPlayer.objects.create(entry=entry, player=player, number=7)
        image, extension = normalize_avatar(png_upload())
        player.photo.save(f"photo.{extension}", image)

        response = self.client.get(f"/api/v1/players/{player.pk}")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["photo_url"])

    def test_captain_can_manage_only_unlinked_player_photo(self):
        player = Player.objects.create(first_name="No", last_name="Account")
        team = Team.objects.create(name="Photo FC", city="Almaty", captain=self.user)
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
        self.assertTrue(Tournament.objects.filter(pk=entry.tournament_id).exists())
        membership = EntryPlayer.objects.create(entry=entry, player=player, number=10)
        self.assertTrue(Tournament.objects.filter(pk=membership.tournament_id).exists())

        url = registrations_operations.update_captain_player_photo(
            self.user.pk, entry.pk, membership.pk, png_upload()
        )

        player.refresh_from_db()
        self.assertTrue(url)
        self.assertTrue(player.photo.name)

        linked_player = Player.objects.create(
            first_name="Linked", last_name="Account", user=self.user
        )
        linked_membership = EntryPlayer.objects.create(entry=entry, player=linked_player, number=11)
        with self.assertRaises(PermissionError):
            registrations_operations.update_captain_player_photo(
                self.user.pk, entry.pk, linked_membership.pk, png_upload()
            )

    def test_image_over_five_megabytes_is_rejected(self):
        upload = SimpleUploadedFile(
            "large.png", b"x" * (5 * 1024 * 1024 + 1), content_type="image/png"
        )
        with self.assertRaisesMessage(ValueError, "5 MB or smaller"):
            normalize_avatar(upload)
