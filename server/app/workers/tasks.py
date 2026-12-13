"""분석 작업: 저장소에서 영상 받기 → analysis 패키지로 분석 → 결과 파일 올리기 → DB 저장."""

from __future__ import annotations

import logging
import tempfile
import traceback
from datetime import datetime, timezone
from pathlib import Path

from app.db import get_sessionmaker
from app.models import Analysis, AnalysisMetric, Feedback
from app.services import analysis_runner
from app.services.references import active_reference, sync_reference_data
from app.services.storage import Storage, get_storage
from app.workers.celery_app import celery_app

log = logging.getLogger(__name__)


def process_analysis(analysis_id: int, storage: Storage | None = None, runner=None) -> str:
    """분석 1건 처리. 결과 상태(done / failed)를 돌려준다. Celery 없이도 호출할 수 있다."""
    storage = storage or get_storage()
    runner = runner or analysis_runner.run_analysis
    with get_sessionmaker()() as db:
        a = db.get(Analysis, analysis_id)
        if a is None:
            log.warning("분석 %s 이 없어요 (삭제됨?)", analysis_id)
            return "missing"
        a.status = "processing"
        a.started_at = datetime.now(timezone.utc)
        a.error_message = None
        db.commit()

        video, user = a.video, a.video.user
        try:
            with tempfile.TemporaryDirectory(prefix="tennis_") as tmp:
                tmp_dir = Path(tmp)
                local = tmp_dir / ("input" + (Path(video.storage_path).suffix or ".mp4"))
                storage.download_file(video.storage_path, local)

                result, kp_file, skeleton = runner(local, tmp_dir / "out", skill_level=user.skill_level)

                prefix = f"results/{user.id}/{a.id}"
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
        except Exception as e:  # 실패 이유를 저장해서 앱에 보여준다
            db.rollback()
            a = db.get(Analysis, analysis_id)
            a.status = "failed"
            a.error_message = str(e)[:1000] or e.__class__.__name__
            log.error("분석 %s 실패\n%s", analysis_id, traceback.format_exc())
        a.finished_at = datetime.now(timezone.utc)
        db.commit()
        return a.status


@celery_app.task(name="analyze_video")
def analyze_video_task(analysis_id: int) -> str:
    return process_analysis(analysis_id)
