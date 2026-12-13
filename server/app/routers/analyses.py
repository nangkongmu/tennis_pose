"""분석 결과·이력·추이."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from app.deps import DbDep, StorageDep, UserDep
from app.models import Analysis, Video
from app.schemas import (
    AnalysisListItem,
    AnalysisOut,
    AnalysisPage,
    FeedbackOut,
    MetricOut,
    StatPoint,
    StatsOut,
)
from app.services.storage import Storage

router = APIRouter(prefix="/analyses", tags=["analyses"])


def analysis_out(a: Analysis, storage: Storage, with_details: bool = True) -> AnalysisOut:
    details = a.details or {}
    return AnalysisOut(
        id=a.id,
        video_id=a.video_id,
        status=a.status,
        total_score=a.total_score,
        impact_frame=a.impact_frame,
        result_video_url=storage.presigned_get_url(a.result_video_path) if a.result_video_path else None,
        keypoints_url=storage.presigned_get_url(a.keypoints_path) if a.keypoints_path else None,
        target_level=a.target_level,
        estimated_level=a.estimated_level,
        standards_version=a.standards_version,
        provisional=details.get("provisional"),
        error_message=a.error_message,
        created_at=a.created_at,
        finished_at=a.finished_at,
        metrics=[
            MetricOut(code=m.metric_code, phase=m.phase, value=m.value,
                      reference=[m.reference_min, m.reference_max]
                      if m.reference_min is not None and m.reference_max is not None else [],
                      score=m.score)
            for m in a.metrics
        ],
        feedbacks=[
            FeedbackOut(priority=f.priority, metric=f.metric_code, message=f.message,
                        source=f.source, highlight_joint=f.highlight_joint)
            for f in a.feedbacks
        ],
        details=details if with_details else None,
    )


def _mine(user_id: int):
    return select(Analysis).join(Video).where(Video.user_id == user_id)


@router.get("", response_model=AnalysisPage)
def list_analyses(
    user: UserDep,
    db: DbDep,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AnalysisPage:
    total = db.scalar(select(func.count()).select_from(_mine(user.id).subquery())) or 0
    rows = db.scalars(
        _mine(user.id).order_by(Analysis.created_at.desc(), Analysis.id.desc())
        .offset((page - 1) * size).limit(size)
    ).all()
    items = [
        AnalysisListItem(id=a.id, video_id=a.video_id, status=a.status, total_score=a.total_score,
                         stroke_type=a.video.stroke_type, created_at=a.created_at)
        for a in rows
    ]
    return AnalysisPage(page=page, size=size, total=total, items=items)


@router.get("/stats", response_model=StatsOut)
def stats(user: UserDep, db: DbDep, limit: Annotated[int, Query(ge=1, le=200)] = 50) -> StatsOut:
    """끝난 분석들의 총점·지표별 점수 추이 (오래된 것부터)."""
    rows = db.scalars(
        _mine(user.id).where(Analysis.status == "done")
        .order_by(Analysis.created_at.desc(), Analysis.id.desc()).limit(limit)
    ).all()
    rows = list(reversed(rows))
    out = StatsOut(total_score=[], metrics={})
    for a in rows:
        date = a.finished_at or a.created_at
        out.total_score.append(StatPoint(analysis_id=a.id, date=date, value=a.total_score, score=a.total_score))
        for m in a.metrics:
            out.metrics.setdefault(m.metric_code, []).append(
                StatPoint(analysis_id=a.id, date=date, value=m.value, score=m.score))
    return out


@router.get("/{analysis_id}", response_model=AnalysisOut)
def get_analysis(analysis_id: int, user: UserDep, db: DbDep, storage: StorageDep) -> AnalysisOut:
    a = db.get(Analysis, analysis_id)
    if a is None or a.video.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "분석 결과를 찾을 수 없어요")
    return analysis_out(a, storage)
