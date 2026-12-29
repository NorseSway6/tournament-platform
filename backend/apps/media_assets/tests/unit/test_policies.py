import pytest

from apps.media_assets.domain.policies import MAX_IMAGE_SIZE


@pytest.mark.parametrize("size", [1, MAX_IMAGE_SIZE])
def test_accepted_image_sizes(avatar_policy, size):
    avatar_policy.validate_size(size)


def test_oversized_image_rejected(avatar_policy):
    with pytest.raises(ValueError):
        avatar_policy.validate_size(MAX_IMAGE_SIZE + 1)


@pytest.mark.parametrize(
    "image_format,extension", [("JPEG", "jpg"), ("PNG", "png"), ("WEBP", "webp")]
)
def test_supported_image_formats(avatar_policy, image_format, extension):
    assert avatar_policy.extension(image_format) == extension


@pytest.mark.parametrize("image_format", [None, "GIF", "SVG", "BMP"])
def test_unsupported_image_formats(avatar_policy, image_format):
    with pytest.raises(ValueError):
        avatar_policy.extension(image_format)
