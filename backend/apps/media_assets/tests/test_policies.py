import pytest

from apps.media_assets.domain.policies import (
    MAX_IMAGE_SIZE,
    validate_image_format,
    validate_image_size,
)


def test_image_size_and_format_limits():
    validate_image_size(MAX_IMAGE_SIZE)
    validate_image_format("PNG")
    with pytest.raises(ValueError):
        validate_image_size(MAX_IMAGE_SIZE + 1)
    with pytest.raises(ValueError):
        validate_image_format("GIF")
