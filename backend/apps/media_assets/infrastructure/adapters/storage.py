from functools import cached_property

import boto3
from botocore.config import Config
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from storages.backends.s3 import S3Storage


class MinioPrivateStorage(S3Storage):
    """Хранит файлы через внутренний адрес MinIO и подписывает внешние ссылки."""

    @cached_property
    def public_client(self):
        endpoint = settings.MINIO_PUBLIC_ENDPOINT_URL
        if not endpoint:
            raise ImproperlyConfigured("MINIO_PUBLIC_ENDPOINT_URL must be configured")
        return boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_S3_REGION_NAME,
            config=Config(
                signature_version=settings.AWS_S3_SIGNATURE_VERSION,
                s3={"addressing_style": settings.AWS_S3_ADDRESSING_STYLE},
            ),
        )

    def url(self, name, parameters=None, expire=None, http_method=None):
        """Подписывает URL с host, доступным браузеру, не меняя адрес загрузки."""
        if not self.querystring_auth:
            return super().url(name, parameters, expire, http_method)
        params = {"Bucket": self.bucket_name, "Key": name}
        params.update(parameters or {})
        return self.public_client.generate_presigned_url(
            "get_object",
            Params=params,
            ExpiresIn=expire or settings.AWS_QUERYSTRING_EXPIRE,
            HttpMethod=http_method,
        )
