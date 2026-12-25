import warnings
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_IMAGE_EDGE = 512
IMAGE_FORMATS = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}


def normalize_avatar(upload: UploadedFile) -> tuple[ContentFile, str]:
    """Проверяет загруженное изображение и удаляет метаданные при пересохранении."""
    if upload.size > MAX_IMAGE_SIZE:
        raise ValueError("Image must be 5 MB or smaller")

    try:
        source = upload.read()
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(source)) as image:
                image_format = image.format
                image.verify()
            if image_format not in IMAGE_FORMATS:
                raise ValueError("Only JPEG, PNG and WebP images are supported")

            with Image.open(BytesIO(source)) as image:
                image = ImageOps.exif_transpose(image)
                image.thumbnail((MAX_IMAGE_EDGE, MAX_IMAGE_EDGE), Image.Resampling.LANCZOS)
                if image_format == "JPEG":
                    if image.mode not in ("RGB", "L"):
                        background = Image.new("RGB", image.size, "white")
                        if "A" in image.getbands():
                            background.paste(image, mask=image.getchannel("A"))
                        else:
                            background.paste(image.convert("RGB"))
                        image = background
                    elif image.mode == "L":
                        image = image.convert("RGB")
                elif image_format == "PNG" and image.mode not in (
                    "RGB",
                    "RGBA",
                    "L",
                    "LA",
                    "P",
                ):
                    image = image.convert("RGBA")
                elif image_format == "WEBP" and image.mode not in ("RGB", "RGBA"):
                    image = image.convert("RGBA" if "A" in image.getbands() else "RGB")

                output = BytesIO()
                image.save(output, format=image_format)
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise ValueError("Uploaded file is not a valid image") from exc

    _, extension = IMAGE_FORMATS[image_format]
    return ContentFile(output.getvalue()), extension


def signed_image_url(image_field) -> str | None:
    """Формирует временную ссылку на изображение, если оно задано."""
    return image_field.url if image_field and image_field.name else None
