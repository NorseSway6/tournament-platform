import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart


@pytest.fixture
def avatar_request(user_factory, auth_headers, memory_storage):
    user = user_factory()

    def upload(client, content):
        body = encode_multipart(
            BOUNDARY, {"file": SimpleUploadedFile("avatar.png", content, content_type="image/png")}
        )
        return client.put(
            "/api/v1/me/avatar", body, content_type=MULTIPART_CONTENT, **auth_headers(user)
        )

    return user, upload
