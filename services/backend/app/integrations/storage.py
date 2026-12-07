from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import boto3
from botocore.client import Config

from app.core.config import get_settings


class BlobStorage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...

    def get(self, key: str) -> bytes: ...

    def presigned_get(self, key: str, expires_seconds: int = 300) -> str: ...


@dataclass
class LocalStorage:
    root: Path

    def _path(self, key: str) -> Path:
        target = (self.root / key).resolve()
        if self.root.resolve() not in target.parents:
            raise ValueError("非法对象存储键")
        return target

    def put(self, key: str, data: bytes, content_type: str) -> None:
        del content_type
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def presigned_get(self, key: str, expires_seconds: int = 300) -> str:
        del key, expires_seconds
        raise NotImplementedError("local storage 仅用于开发，通过受权 API 读取")


@dataclass
class S3Storage:
    bucket: str

    def __post_init__(self) -> None:
        settings = get_settings()
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
            config=Config(signature_version="s3v4"),
        )

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
            ServerSideEncryption="AES256",
        )

    def get(self, key: str) -> bytes:
        response = self.client.get_object(Bucket=self.bucket, Key=key)
        return response["Body"].read()

    def presigned_get(self, key: str, expires_seconds: int = 300) -> str:
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=expires_seconds,
        )


def get_blob_storage() -> BlobStorage:
    settings = get_settings()
    if settings.storage_backend == "s3":
        return S3Storage(bucket=settings.s3_bucket)
    return LocalStorage(root=Path(settings.local_storage_path))
