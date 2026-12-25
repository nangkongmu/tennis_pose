"""분석 작업: 저장소에서 영상 받기 → analysis 패키지로 분석 → 결과 파일 올리기 → DB 저장."""

from __future__ import annotations

import logging
import tempfile
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

from celery.signals import worker_ready
from sqlalchemy import select

from analysis.errors import AnalysisError
from app.config import get_settings
from app.db import get_sessionmaker
from app.models import Analysis, AnalysisMetric, Feedback, Video
from app.services import analysis_runner
from app.services.queue import enqueue_analysis
from app.services.references import active_reference, sync_reference_data
from app.services.storage import Storage, get_storage
from app.workers.celery_app import celery_app

log = logging.getLogger(__name__)

UNFINISHED = ("queued", "processing")
INTERNAL_ERROR = "분석 중에 문제가 생겼어요. 다시 해 보고, 계속 안 되면 다른 영상으로 해 주세요"


def process_analysis(analysis_id: int, storage: Storage | None = None, runner=None) -> str:
    """분석 1건 처리. 결과 상태(done / failed)를 돌려준다. Celery 없이도 호출할 수 있다."""
    storage = storage or get_storage()
    runner = runner or analysis_runner.run_analysis
    with get_sessionmaker()() as db:
        a = db.get(Analysis, analysis_id)
        if a is None:
            log.warning("분석 %s 이 없어요 (삭제됨?)", analysis_id)
            return "missing"
        if a.status not in UNFINISHED:  # 같은 작업이 큐에 두 번 들어온 경우
            return a.status
        a.status = "processing"
        a.started_at = datetime.now(timezone.utc)
        a.error_message = None
        db.commit()

        video, user = a.video, a.video.user
        prefix = f"results/{user.id}/{analysis_id}"
        try:
            with tempfile.TemporaryDirectory(prefix="tennis_") as tmp:
                tmp_dir = Path(tmp)
                local = tmp_dir / ("input" + (Path(video.storage_path).suffix or ".mp4"))
                storage.download_file(video.storage_path, local)

                result, kp_file, skeleton = runner(local, tmp_dir / "out", skill_level=user.skill_level,
                                                  hand=user.dominant_hand)

                storage.upload_file(kp_file, f"{prefix}/keypoints.json", "application/json")
                a.keypoints_path = f"{prefix}/keypoints.json"
                if skeleton is not None:
                    storage.upload_file(skeleton, f"{prefix}/skeleton.mp4", "video/mp4")
                    a.result_video_path = f"{prefix}/skeleton.mp4"

            sync_reference_data(db)
            ref = active_reference(db, video.stroke_type)
            a.reference_id = ref.id if ref else None
            a.total_score = result.total_score
            a.impact_frame = result.impact_frame
            a.target_level = result.target_level
            a.estimated_level = result.estimated_level
            a.standards_version = result.standards_version
            a.model_version = result.model_version
            a.details = result.details
            video.fps = int(round(result.fps))
            video.duration_sec = result.duration_sec
            a.metrics = [
                AnalysisMetric(metric_code=m.metric_code, phase=m.phase, value=m.value,
                               reference_value=m.reference_value, reference_min=m.reference_min,
                               reference_max=m.reference_max, score=m.score)
                for m in result.metrics
            ]
            a.feedbacks = [
                Feedback(metric_code=f.metric_code, priority=f.priority, message=f.message,
                         source=f.source, highlight_joint=f.highlight_joint)
                for f in result.feedbacks
            ]
            a.status = "done"
            a.finished_at = datetime.now(timezone.utc)
            db.commit()
        except Exception as e:  # 실패 이유를 저장해서 앱에 보여준다
            db.rollback()
            db.expire_all()
            a = db.get(Analysis, analysis_id)
            if a is None:  # 분석하는 동안 사용자가 영상을 지웠다 → 올린 결과 파일도 치운다
                log.info("분석 %s 은 도중에 삭제됨", analysis_id)
                for name in ("keypoints.json", "skeleton.mp4"):
                    storage.delete(f"{prefix}/{name}")
                return "missing"
            log.error("분석 %s 실패\n%s", analysis_id, traceback.format_exc())
            a.status = "failed"
            a.error_message = str(e) if isinstance(e, AnalysisError) else INTERNAL_ERROR
            a.finished_at = datetime.now(timezone.utc)
            db.commit()
        return a.status


@celery_app.task(name="analyze_video")
def analyze_video_task(analysis_id: int) -> str:
    return process_analysis(analysis_id)


def cleanup_unregistered(storage: Storage | None = None, now: datetime | None = None) -> list[str]:
    """올리기만 하고 등록(POST /videos)하지 않은 지 오래된 영상을 지운다. 지운 경로들을 돌려준다."""
    storage = storage or get_storage()
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(hours=get_settings().unregistered_keep_hours)
    old = [key for key, uploaded in storage.list_files("videos/") if uploaded < cutoff]
    if not old:
        return []
    with get_sessionmaker()() as db:
        registered = set(db.scalars(select(Video.storage_path)))
    if not registered:  # DB 가 비었으면 DB 를 잃어버린 것일 수 있다. 영상까지 지우지 않는다
        log.warning("DB 에 영상이 하나도 없어서 저장소 정리를 건너뜀 (파일 %d개)", len(old))
        return []
    removed = [key for key in old if key not in registered]
    for key in removed:
        storage.delete(key)
    if removed:
        log.info("등록되지 않은 영상 %d개를 지움", len(removed))
    return removed


@celery_app.task(name="cleanup_uploads")
def cleanup_uploads_task() -> int:
    return len(cleanup_unregistered())


def requeue_unfinished() -> list[int]:
    """끝나지 않은 분석을 다시 큐에 넣는다. 서버를 껐다 켜면 큐(Redis)가 비어 '대기 중'에 멈추기 때문."""
    with get_sessionmaker()() as db:
        ids = list(db.scalars(select(Analysis.id).where(Analysis.status.in_(UNFINISHED)).order_by(Analysis.id)))
    for analysis_id in ids:
        enqueue_analysis(analysis_id)
    return ids


@worker_ready.connect
def _on_worker_ready(**_) -> None:
    try:
        ids = requeue_unfinished()
        if ids:
            log.warning("끝나지 않은 분석을 다시 시작: %s", ids)
    except Exception:  # 처음 켤 때는 DB 테이블이 아직 없을 수 있다
        log.exception("끝나지 않은 분석을 확인하지 못함")
    try:  # 서버를 1시간 안에 껐다 켜도 정리가 되도록 켤 때도 한 번
        cleanup_uploads_task.delay()
    except Exception:
        log.exception("저장소 정리를 시작하지 못함")
