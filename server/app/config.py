"""설정값. 환경 변수(.env)에서 읽는다. 진짜 키는 코드에 쓰지 않는다."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=lambda: _env(
        "DATABASE_URL", "postgresql+psycopg://tennis:change_me@localhost:5432/tennis_pose"))
    redis_url: str = field(default_factory=lambda: _env("REDIS_URL", "redis://localhost:6379/0"))

    # MinIO(개발) / S3(운영)
    s3_endpoint_url: str = field(default_factory=lambda: _env("S3_ENDPOINT_URL", "http://localhost:9000"))
    # 앱(폰)이 접속할 주소. 비우면 s3_endpoint_url 을 쓴다. 폰에서 쓰려면 PC의 IP로.
    s3_public_endpoint_url: str = field(default_factory=lambda: _env("S3_PUBLIC_ENDPOINT_URL", ""))
    s3_access_key: str = field(default_factory=lambda: _env("S3_ACCESS_KEY", "minioadmin"))
    s3_secret_key: str = field(default_factory=lambda: _env("S3_SECRET_KEY", "change_me"))
    s3_bucket: str = field(default_factory=lambda: _env("S3_BUCKET", "tennis-videos"))
    s3_region: str = field(default_factory=lambda: _env("S3_REGION", "us-east-1"))

    jwt_secret: str = field(default_factory=lambda: _env("JWT_SECRET", "change_me_to_a_long_random_string"))
    jwt_expire_minutes: int = field(default_factory=lambda: int(_env("JWT_EXPIRE_MINUTES", str(60 * 24 * 7))))

    max_upload_mb: int = field(default_factory=lambda: int(_env("MAX_UPLOAD_MB", "200")))
    # 분석 작업을 큐 없이 바로 실행 (테스트용)
    run_tasks_inline: bool = field(default_factory=lambda: _env("RUN_TASKS_INLINE", "0") == "1")


def _normalize_db_url(url: str) -> str:
    """postgresql://... 로 적어도 psycopg(3) 드라이버를 쓰게 한다."""
    for old in ("postgresql://", "postgres://"):
        if url.startswith(old):
            return "postgresql+psycopg://" + url[len(old):]
    return url


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    object.__setattr__(s, "database_url", _normalize_db_url(s.database_url))
    return s
