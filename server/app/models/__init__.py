"""DB 테이블 (기획서 6장, 10개 + 추가 컬럼).

관계: users 1-N videos 1-1 analyses 1-N analysis_metrics / feedbacks,
      reference_swings 1-N analyses
프레임별 관절 좌표처럼 큰 데이터는 S3(MinIO)에 JSON으로 두고 DB에는 경로만 저장한다.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

# PostgreSQL 에서는 BIGSERIAL·JSONB, 테스트용 SQLite 에서는 INTEGER·JSON
BigId = BigInteger().with_variant(Integer, "sqlite")
JsonB = JSON().with_variant(JSONB, "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    nickname: Mapped[str | None] = mapped_column(String(50))
    dominant_hand: Mapped[str] = mapped_column(String(5), default="right")  # right / left
    skill_level: Mapped[str | None] = mapped_column(String(20))  # beginner / intermediate / advanced
    height_cm: Mapped[int | None] = mapped_column(SmallInteger)
    data_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    videos: Mapped[list[Video]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Video(Base):
    __tablename__ = "videos"
    __table_args__ = (Index("ix_videos_user_created", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(10), default="upload")  # camera / upload
    stroke_type: Mapped[str] = mapped_column(String(20), default="forehand")
    storage_path: Mapped[str] = mapped_column(Text)
    duration_sec: Mapped[float | None] = mapped_column(Float)
    fps: Mapped[int | None] = mapped_column(SmallInteger)
    setup_check: Mapped[dict | None] = mapped_column(JsonB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="videos")
    analysis: Mapped[Analysis | None] = relationship(
        back_populates="video", cascade="all, delete-orphan", uselist=False
    )


class ReferenceSwing(Base):
    __tablename__ = "reference_swings"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    stroke_type: Mapped[str] = mapped_column(String(20), default="forehand")
    dominant_hand: Mapped[str] = mapped_column(String(5), default="right")
    keypoints_path: Mapped[str | None] = mapped_column(Text)
    metric_ranges: Mapped[dict | None] = mapped_column(JsonB)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Analysis(Base):
    __tablename__ = "analyses"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    video_id: Mapped[int] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), unique=True)
    reference_id: Mapped[int | None] = mapped_column(ForeignKey("reference_swings.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(15), default="queued", index=True)  # queued/processing/done/failed
    total_score: Mapped[int | None] = mapped_column(SmallInteger)
    impact_frame: Mapped[int | None] = mapped_column(Integer)
    keypoints_path: Mapped[str | None] = mapped_column(Text)
    result_video_path: Mapped[str | None] = mapped_column(Text)
    error_message: Mapped[str | None] = mapped_column(Text)
    # 추가 컬럼 (기획서 6장 끝)
    target_level: Mapped[str | None] = mapped_column(String(20))
    estimated_level: Mapped[str | None] = mapped_column(String(20))
    standards_version: Mapped[str | None] = mapped_column(String(20))
    model_version: Mapped[str | None] = mapped_column(String(20))
    # 분석 엔진이 준 결과 전체 (구간, 실력 추정 확률, DTW 비교 등)
    details: Mapped[dict | None] = mapped_column(JsonB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    video: Mapped[Video] = relationship(back_populates="analysis")
    reference: Mapped[ReferenceSwing | None] = relationship()
    metrics: Mapped[list[AnalysisMetric]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan", order_by="AnalysisMetric.id"
    )
    feedbacks: Mapped[list[Feedback]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan", order_by="Feedback.priority"
    )


class AnalysisMetric(Base):
    __tablename__ = "analysis_metrics"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    metric_code: Mapped[str] = mapped_column(String(30))  # knee_flexion, elbow_angle, ...
    phase: Mapped[str] = mapped_column(String(15))  # backswing / impact / follow_through
    value: Mapped[float | None] = mapped_column(Float)
    reference_value: Mapped[float | None] = mapped_column(Float)  # 기준 범위 가운데 값
    reference_min: Mapped[float | None] = mapped_column(Float)
    reference_max: Mapped[float | None] = mapped_column(Float)
    score: Mapped[int | None] = mapped_column(SmallInteger)

    analysis: Mapped[Analysis] = relationship(back_populates="metrics")


class Feedback(Base):
    __tablename__ = "feedbacks"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    metric_code: Mapped[str] = mapped_column(String(30))
    priority: Mapped[int] = mapped_column(SmallInteger)  # 1이 가장 중요
    message: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(10), default="rule")  # rule / llm (지금은 rule만)
    demo_animation_id: Mapped[int | None] = mapped_column(
        ForeignKey("demo_animations.id", ondelete="SET NULL"))
    highlight_joint: Mapped[str | None] = mapped_column(String(30))
    helpful: Mapped[bool | None] = mapped_column(Boolean)

    analysis: Mapped[Analysis] = relationship(back_populates="feedbacks")


class MetricStandard(Base):
    __tablename__ = "metric_standards"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    version: Mapped[str] = mapped_column(String(20))
    stroke_type: Mapped[str] = mapped_column(String(20))
    skill_level: Mapped[str] = mapped_column(String(20))
    metric_code: Mapped[str] = mapped_column(String(30))
    phase: Mapped[str] = mapped_column(String(15))
    min_value: Mapped[float] = mapped_column(Float)
    max_value: Mapped[float] = mapped_column(Float)
    weight: Mapped[float | None] = mapped_column(Float)
    sample_count: Mapped[int | None] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class MlModel(Base):
    __tablename__ = "ml_models"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    model_type: Mapped[str] = mapped_column(String(30))  # stroke_classifier / skill_estimator
    version: Mapped[str] = mapped_column(String(20))
    file_path: Mapped[str] = mapped_column(Text)
    metrics: Mapped[dict | None] = mapped_column(JsonB)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DemoAnimation(Base):
    __tablename__ = "demo_animations"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    stroke_type: Mapped[str] = mapped_column(String(20))
    skill_level: Mapped[str] = mapped_column(String(20))
    glb_path: Mapped[str] = mapped_column(Text)
    impact_frame: Mapped[int | None] = mapped_column(Integer)
    metric_values: Mapped[dict | None] = mapped_column(JsonB)


class TrainingSample(Base):
    __tablename__ = "training_samples"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    source: Mapped[str] = mapped_column(String(20))  # self_recorded / coach / thetis / user_consent
    stroke_type: Mapped[str] = mapped_column(String(20))
    skill_level: Mapped[str] = mapped_column(String(20))
    keypoints_path: Mapped[str] = mapped_column(Text)
    features: Mapped[dict | None] = mapped_column(JsonB)
    coach_labels: Mapped[dict | None] = mapped_column(JsonB)
    person_id: Mapped[str | None] = mapped_column(String(40))
