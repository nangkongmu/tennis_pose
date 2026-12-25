"""FastAPI 앱. 실행: uvicorn app.main:app --reload (server 폴더에서)

API 문서: http://localhost:8000/docs
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.body_limit import BodyLimitMiddleware
from app.db import get_sessionmaker
from app.routers import analyses, auth, references, setup_check, users, videos
from app.services.references import sync_reference_data
from app.services.storage import get_storage

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # 시작할 때: 저장소 버킷 만들기, 기준 스윙·기준 범위 DB에 채우기
    try:
        get_storage().ensure_bucket()
    except Exception as e:
        log.warning("저장소(MinIO) 연결 실패: %s", e)
    try:
        with get_sessionmaker()() as db:
            sync_reference_data(db)
    except Exception as e:
        log.warning("기준 데이터 채우기 실패 (alembic upgrade head 했나요?): %s", e)
    yield


app = FastAPI(title="테니스 자세 코칭 API", version="0.1.0", lifespan=lifespan)
app.add_middleware(BodyLimitMiddleware)

API_PREFIX = "/api/v1"
for r in (auth.router, users.router, videos.router, analyses.router, references.router,
          setup_check.router):
    app.include_router(r, prefix=API_PREFIX)


@app.get("/health", tags=["health"])
def health() -> dict:
    return {"status": "ok"}
