"""분석 작업을 큐(Celery)에 넣는다."""

from __future__ import annotations

from app.config import get_settings


def enqueue_analysis(analysis_id: int) -> None:
    if get_settings().run_tasks_inline:  # 큐 없이 바로 실행 (테스트용)
        from app.workers.tasks import process_analysis

        process_analysis(analysis_id)
        return
    from app.workers.tasks import analyze_video_task

    analyze_video_task.delay(analysis_id)
