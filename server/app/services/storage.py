"""영상·결과 파일 저장소 (개발: MinIO, 운영: S3). boto3 로 둘 다 같은 코드.

DB에는 버킷 안 경로(key)만 저장한다. 예: videos/1/3f2a....mp4
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import BinaryIO, Protocol

from app.config import Settings, get_settings


class Storage(Protocol):
    def ensure_bucket(self) -> None: ...
    def upload_file(self, local_path: str | Path, key: str, content_type: str | None = None) -> None: ...
    def upload_fileobj(self, fileobj: BinaryIO, key: str, content_type: str | None = None) -> None: ...
    def download_file(self, key: str, local_path: str | Path) -> None: ...
    def size(self, key: str) -> int | None: ...
    def delete(self, key: str) -> None: ...
    def presigned_get_url(self, key: str, expires: int = 3600) -> str: ...
    def presigned_put_url(self, key: str, content_type: str, size: int, expires: int = 900) -> str: ...
    def list_files(self, prefix: str) -> Iterator[tuple[str, datetime]]: ...


class S3Storage:
    def __init__(self, settings: Settings) -> None:
        import boto3
        from botocore.config import Config

        self.bucket = settings.s3_bucket
        common = dict(
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )
        self.client = boto3.client("s3", endpoint_url=settings.s3_endpoint_url or None, **common)
        # 폰·브라우저에 줄 URL 은 바깥에서 접속 가능한 주소로 서명해야 한다
        public = settings.s3_public_endpoint_url or settings.s3_endpoint_url
        self.public_client = boto3.client("s3", endpoint_url=public or None, **common)

    def ensure_bucket(self) -> None:
        from botocore.exceptions import ClientError

        try:
            self.client.head_bucket(Bucket=self.bucket)
        except ClientError:
            self.client.create_bucket(Bucket=self.bucket)

    def upload_file(self, local_path, key, content_type=None):
        extra = {"ContentType": content_type} if content_type else None
        self.client.upload_file(str(local_path), self.bucket, key, ExtraArgs=extra)

    def upload_fileobj(self, fileobj, key, content_type=None):
        extra = {"ContentType": content_type} if content_type else None
        self.client.upload_fileobj(fileobj, self.bucket, key, ExtraArgs=extra)

    def download_file(self, key, local_path):
        self.client.download_file(self.bucket, key, str(local_path))

    def size(self, key):
        """파일 크기(바이트). 파일이 없으면 None."""
        from botocore.exceptions import ClientError

        try:
            return int(self.client.head_object(Bucket=self.bucket, Key=key)["ContentLength"])
        except ClientError:
            return None

    def delete(self, key):
        self.client.delete_object(Bucket=self.bucket, Key=key)

    def presigned_get_url(self, key, expires=3600):
        return self.public_client.generate_presigned_url(
            "get_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=expires
        )

    def list_files(self, prefix):
        """prefix 로 시작하는 파일들의 (경로, 올린 시각)."""
        for page in self.client.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=prefix):
            for obj in page.get("Contents", []):
                yield obj["Key"], obj["LastModified"]

    def presigned_put_url(self, key, content_type, size, expires=900):
        """이 형식·이 크기(바이트)의 파일만 올릴 수 있는 주소."""
        return self.public_client.generate_presigned_url(
            "put_object",
            Params={"Bucket": self.bucket, "Key": key, "ContentType": content_type, "ContentLength": size},
            ExpiresIn=expires,
        )


@lru_cache
def get_storage() -> Storage:
    return S3Storage(get_settings())
