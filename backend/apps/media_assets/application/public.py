from typing import Protocol


class PhotoTarget(Protocol):
    @property
    def name(self) -> str: ...
    def stage(self, filename: str, content) -> None: ...
    def save(self) -> None: ...
    def reset(self, name: str) -> None: ...
    def delete(self, name: str) -> None: ...
    def url(self) -> str | None: ...


class ImageProcessor(Protocol):
    def __call__(self, upload) -> tuple[object, str]: ...


def replace_photo(target: PhotoTarget, upload, normalize: ImageProcessor) -> str | None:
    """Сохраняет новую фотографию и удаляет предыдущий файл после сохранения ссылки."""
    old_name = target.name
    if upload is None:
        if not old_name:
            return None
        target.reset("")
        target.save()
        target.delete(old_name)
        return None

    content, extension = normalize(upload)
    try:
        target.stage(f"avatar.{extension}", content)
        new_name = target.name
        target.save()
    except Exception:
        if target.name and target.name != old_name:
            target.delete(target.name)
        target.reset(old_name)
        raise
    if old_name and old_name != new_name:
        target.delete(old_name)
    return target.url()
