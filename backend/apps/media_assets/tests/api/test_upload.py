import pytest

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "content", [b"not an image", b"x" * (5 * 1024 * 1024 + 1)], ids=["invalid-image", "oversize"]
)
def test_invalid_avatar_is_rejected(client, avatar_request, content):
    user, upload = avatar_request
    response = upload(client, content)
    assert response.status_code == 400
    user.refresh_from_db()
    assert not user.avatar.name
