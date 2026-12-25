MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_IMAGE_EDGE = 512
IMAGE_FORMATS = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}


def validate_image_size(size: int) -> None:
    if size > MAX_IMAGE_SIZE:
        raise ValueError("Image must be 5 MB or smaller")


def validate_image_format(image_format: str | None) -> None:
    if image_format not in IMAGE_FORMATS:
        raise ValueError("Only JPEG, PNG and WebP images are supported")
