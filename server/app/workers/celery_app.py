"""Celery 설정. 실행: celery -A app.workers.celery_app worker --loglevel=info --concurrency=1"""

from __future__ import annotations

from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery("tennis_pose", broker=settings.redis_url, backend=settings.redis_url,
                    include=["app.workers.tasks"])
celery_app.conf.update(
    task_acks_late=True,  # 워커가 죽으면 작업을 다시 받는다
    worker_prefetch_multiplier=1,  # 분석은 무거우니 하나씩
    task_soft_time_limit=900,  # 15분 넘게 걸리면 실패로 처리 (다음 분석이 막히지 않게)
    task_track_started=True,
    result_expires=3600,
    timezone="Asia/Seoul",
    # 워커를 -B 로 켜면 1시간마다 실행 (worker 를 여러 개 띄우면 -B 는 하나만)
    beat_schedule={"cleanup-uploads": {"task": "cleanup_uploads", "schedule": 3600.0}},
)
