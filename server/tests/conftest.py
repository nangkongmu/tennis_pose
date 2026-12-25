"""서버 테스트 준비: SQLite 임시 DB, 메모리 저장소, 가짜 분석(합성 스윙).

진짜 PostgreSQL·MinIO·Redis·MediaPipe 없이 API 흐름 전체를 확인한다.
"""

from __future__ import annotations

import io
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

SERVER = Path(__file__).resolve().parents[1]
ROOT = SERVER.parent
for p in (str(SERVER), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

os.environ["DATABASE_URL"] = "sqlite://"  # 아래에서 파일 DB로 바꾼다
os.environ["RUN_TASKS_INLINE"] = "1"
os.environ["JWT_SECRET"] = "test-secret-at-least-32-bytes-long-xxxx"


class MemoryStorage:
    """S3 대신 메모리에 파일을 둔다."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.uploaded: dict[str, datetime] = {}  # 안 적힌 파일은 방금 올린 것으로 본다

    def ensure_bucket(self) -> None:
        pass

    def upload_file(self, local_path, key, content_type=None):
        self.files[key] = Path(local_path).read_bytes()

    def upload_fileobj(self, fileobj, key, content_type=None):
        self.files[key] = fileobj.read()

    def download_file(self, key, local_path):
        Path(local_path).write_bytes(self.files[key])

    def size(self, key):
        return len(self.files[key]) if key in self.files else None

    def delete(self, key):
        self.files.pop(key, None)

    def presigned_get_url(self, key, expires=3600):
        return f"http://storage.test/{key}?get"

    def list_files(self, prefix):
        now = datetime.now(timezone.utc)
        return [(k, self.uploaded.get(k, now)) for k in self.files if k.startswith(prefix)]

    def presigned_put_url(self, key, content_type, size, expires=900):
        return f"http://storage.test/{key}?put"


class MemoryCounter:
    """Redis 대신 메모리에 횟수를 센다."""

    def __init__(self) -> None:
        self.counts: dict[str, int] = {}

    def hit(self, key, window):
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key], window

    def reset(self, key):
        self.counts.pop(key, None)


def fake_runner(video_path, work_dir, skill_level=None, hand="auto", render=True):
    """MediaPipe 대신 합성 스윙 관절로 진짜 analysis.coach 를 돌린다."""
    from analysis.coach import coach
    from analysis.errors import AnalysisError
    from analysis.pose_extractor import PoseSequence
    from analysis.tests.conftest import standing_pose
    from analysis.tests.test_swing_detector import make_swing
    from app.services import analysis_runner as ar

    if b"broken" in Path(video_path).read_bytes():
        raise AnalysisError("영상에서 사람을 거의 찾지 못했어요")
    if b"crash" in Path(video_path).read_bytes():
        raise RuntimeError("secret /tmp/path")
    raw = PoseSequence(make_swing(standing_pose()), 30.0, 600, 600)
    result = coach(raw, level=skill_level, hand=hand)
    metrics, feedbacks = ar.to_rows(result)
    work_dir.mkdir(parents=True, exist_ok=True)
    kp = work_dir / "keypoints.json"
    kp.write_text("{}", encoding="utf-8")
    skel = work_dir / "skeleton.mp4"
    skel.write_bytes(b"video")
    total = result["score"]["total"]
    run = ar.RunResult(
        total_score=None if total is None else int(round(total)),
        impact_frame=int(result["phases"]["impact"]), fps=30.0, frames=raw.num_frames,
        duration_sec=raw.num_frames / 30.0, target_level=result["score"]["target_level"],
        estimated_level=None, standards_version=result["standards_version"], model_version=None,
        metrics=metrics, feedbacks=feedbacks,
        details={"hand": result["hand"], "phases": result["phases"], "provisional": result["provisional"]},
    )
    return run, kp, skel


@pytest.fixture
def storage() -> MemoryStorage:
    return MemoryStorage()


@pytest.fixture
def client(tmp_path, monkeypatch, storage):
    from fastapi.testclient import TestClient

    from app import config, db, main  # 패치 전에 import (Depends 가 원래 함수를 잡도록)
    from app.models import Base
    from app.services import analysis_runner, rate_limit, storage as storage_mod
    from app.workers import tasks

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    config.get_settings.cache_clear()
    db.get_engine.cache_clear()
    db.get_sessionmaker.cache_clear()
    Base.metadata.create_all(db.get_engine())

    original_get_storage = storage_mod.get_storage
    monkeypatch.setattr(storage_mod, "get_storage", lambda: storage)
    monkeypatch.setattr(tasks, "get_storage", lambda: storage)
    monkeypatch.setattr(analysis_runner, "run_analysis", fake_runner)

    monkeypatch.setattr(main, "get_storage", lambda: storage)
    main.app.dependency_overrides[original_get_storage] = lambda: storage
    counter = MemoryCounter()
    main.app.dependency_overrides[rate_limit.get_counter] = lambda: counter
    with TestClient(main.app) as c:
        yield c
    main.app.dependency_overrides.clear()
    db.get_engine().dispose()
    db.get_engine.cache_clear()
    db.get_sessionmaker.cache_clear()


def signup_and_login(client, email="a@test.com", password="password123", **extra) -> dict:
    r = client.post("/api/v1/auth/signup", json={"email": email, "password": password, **extra})
    assert r.status_code == 201, r.text
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth(client) -> dict:
    return signup_and_login(client)


def video_file(content: bytes = b"fake video") -> dict:
    return {"file": ("swing.mp4", io.BytesIO(content), "video/mp4")}
