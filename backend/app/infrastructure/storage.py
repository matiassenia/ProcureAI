import re
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.application.errors import ProcessingError
from app.application.ports import DocumentStorage
from app.infrastructure.config import Settings, get_settings


def validate_key(key: str) -> str:
    if not re.fullmatch(r"[a-f0-9]{32}", key):
        raise ProcessingError("invalid_storage_key", "Clave de almacenamiento inválida.")
    return key


class LocalDocumentStorage:
    backend = "local"

    def __init__(self, root: Path):
        self.root = root.resolve()

    def _path(self, key: str) -> Path:
        path = self.root / validate_key(key)
        if path.is_symlink():
            raise ProcessingError("invalid_storage_key", "No se admiten enlaces en almacenamiento.")
        return path

    def put(self, key: str, data: bytes, content_type: str) -> None:
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            with self._path(key).open("xb") as target:
                target.write(data)
        except OSError as exc:
            raise ProcessingError("storage_unavailable", "No se pudo guardar el original local.") from exc

    def get(self, key: str) -> bytes:
        try:
            return self._path(key).read_bytes()
        except OSError as exc:
            raise ProcessingError("storage_unavailable", "Original local no disponible.") from exc

    def delete(self, key: str) -> None:
        try:
            self._path(key).unlink(missing_ok=True)
        except OSError as exc:
            raise ProcessingError("storage_unavailable", "No se pudo eliminar el objeto local.") from exc


class S3DocumentStorage:
    backend = "s3"

    def __init__(self, settings: Settings, client=None):
        self.bucket = settings.s3_bucket
        self.region = settings.s3_region
        self.client = client or boto3.client(
            "s3", endpoint_url=settings.s3_endpoint_url, region_name=settings.s3_region,
            aws_access_key_id=settings.s3_access_key.get_secret_value(),
            aws_secret_access_key=settings.s3_secret_key.get_secret_value(),
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"},
                          connect_timeout=5, read_timeout=10, retries={"max_attempts": 1}),
        )

    def ensure_bucket(self) -> None:
        try:
            self.client.head_bucket(Bucket=self.bucket)
        except ClientError as exc:
            if exc.response["Error"]["Code"] not in ("404", "NoSuchBucket"):
                raise ProcessingError("storage_unavailable", "Bucket S3 no disponible.") from exc
            try:
                parameters = {"Bucket": self.bucket}
                if self.region != "us-east-1":
                    parameters["CreateBucketConfiguration"] = {"LocationConstraint": self.region}
                self.client.create_bucket(**parameters)
            except (BotoCoreError, ClientError) as create_error:
                raise ProcessingError("storage_unavailable", "No se pudo crear el bucket S3.") from create_error
        except BotoCoreError as exc:
            raise ProcessingError("storage_unavailable", "S3 no disponible.") from exc

    def put(self, key: str, data: bytes, content_type: str) -> None:
        validate_key(key)
        self.ensure_bucket()
        try:
            self.client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type,
                                   IfNoneMatch="*")
        except (BotoCoreError, ClientError) as exc:
            raise ProcessingError("storage_unavailable", "No se pudo guardar el original S3.") from exc

    def get(self, key: str) -> bytes:
        validate_key(key)
        try:
            body = self.client.get_object(Bucket=self.bucket, Key=key)["Body"]
            try:
                return body.read()
            finally:
                body.close()
        except (BotoCoreError, ClientError) as exc:
            raise ProcessingError("storage_unavailable", "Original S3 no disponible.") from exc

    def delete(self, key: str) -> None:
        validate_key(key)
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
        except (BotoCoreError, ClientError) as exc:
            raise ProcessingError("storage_unavailable", "No se pudo eliminar el objeto S3.") from exc


def make_storage(settings: Settings, backend: str | None = None) -> DocumentStorage:
    selected = backend or settings.storage_backend
    if selected == "local":
        return LocalDocumentStorage(settings.local_storage_path)
    if selected == "s3":
        return S3DocumentStorage(settings)
    raise ProcessingError("invalid_storage", "Proveedor de almacenamiento desconocido.")


def get_storage() -> DocumentStorage:
    return make_storage(get_settings())
