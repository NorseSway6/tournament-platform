import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.media_assets.infrastructure.adapters.images import normalize_avatar


def test_normalizes_upload_and_removes_image_metadata(png_upload):
    metadata = Image.Exif()
    metadata[0x010E] = "Private image description"
    upload = png_upload(exif=metadata)
    with Image.open(upload) as source:
        assert source.getexif()[0x010E] == "Private image description"
    upload.seek(0)
    content, extension = normalize_avatar(upload)
    with Image.open(content) as image:
        assert image.size == (512, 384)
        assert image.format == "PNG"
        assert extension == "png"
        assert not image.info.get("exif")


def test_image_over_five_megabytes_is_rejected():
    upload = SimpleUploadedFile("large.png", b"x" * (5 * 1024 * 1024 + 1), content_type="image/png")
    with pytest.raises(ValueError, match="5 MB or smaller"):
        normalize_avatar(upload)
