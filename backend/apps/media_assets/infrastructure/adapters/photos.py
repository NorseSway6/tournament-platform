from apps.media_assets.infrastructure.adapters.images import signed_image_url


class DjangoPhotoTarget:
    def __init__(self, instance, field_name: str):
        self.instance = instance
        self.field_name = field_name
        self.field = getattr(instance, field_name)

    @property
    def name(self):
        return self.field.name

    def stage(self, filename, content):
        self.field.save(filename, content, save=False)

    def save(self):
        self.instance.save(update_fields=[self.field_name])

    def reset(self, name):
        self.field.name = name

    def delete(self, name):
        self.field.storage.delete(name)

    def url(self):
        return signed_image_url(self.field)
