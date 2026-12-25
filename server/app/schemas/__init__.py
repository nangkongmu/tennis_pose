"""API 요청·응답 모양 (Pydantic)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Level = Literal["beginner", "intermediate", "advanced"]
Hand = Literal["right", "left"]


# ---------- 로그인 ----------
class SignupIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    nickname: str | None = Field(default=None, max_length=50)
    dominant_hand: Hand = "right"
    skill_level: Level | None = None
    height_cm: int | None = Field(default=None, ge=80, le=250)
    data_consent: bool = False

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, v: str) -> str:
        # bcrypt 는 72바이트까지만 받는다 (한글은 한 글자가 3바이트)
        if len(v.encode("utf-8")) > 72:
            raise ValueError("비밀번호가 너무 길어요")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    nickname: str | None
    dominant_hand: str
    skill_level: str | None
    height_cm: int | None
    data_consent: bool
    created_at: datetime


class UserUpdate(BaseModel):
    nickname: str | None = Field(default=None, max_length=50)
    dominant_hand: Hand | None = None
    skill_level: Level | None = None
    height_cm: int | None = Field(default=None, ge=80, le=250)
    data_consent: bool | None = None


# ---------- 영상 ----------
class UploadUrlIn(BaseModel):
    filename: str = "swing.mp4"
    content_type: str = "video/mp4"
    size: int = Field(ge=1, description="영상 크기(바이트). 이 크기로만 올릴 수 있다")


class UploadUrlOut(BaseModel):
    upload_url: str
    storage_path: str
    method: str = "PUT"
    headers: dict[str, str]
    expires_in: int


class VideoIn(BaseModel):
    storage_path: str
    source: Literal["camera", "upload"] = "upload"
    stroke_type: Literal["forehand"] = "forehand"
    setup_check: dict | None = None


class VideoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    stroke_type: str
    storage_path: str
    duration_sec: float | None
    fps: int | None
    setup_check: dict | None
    created_at: datetime
    analysis_id: int | None = None


# ---------- 분석 ----------
class MetricOut(BaseModel):
    code: str
    phase: str
    value: float | None
    reference: list[float]
    score: int | None


class FeedbackOut(BaseModel):
    priority: int
    metric: str
    message: str
    source: str
    highlight_joint: str | None


class AnalysisOut(BaseModel):
    id: int
    video_id: int
    status: str
    total_score: int | None = None
    impact_frame: int | None = None
    result_video_url: str | None = None
    keypoints_url: str | None = None
    target_level: str | None = None
    estimated_level: str | None = None
    standards_version: str | None = None
    provisional: bool | None = None
    error_message: str | None = None
    created_at: datetime | None = None
    finished_at: datetime | None = None
    metrics: list[MetricOut] = []
    feedbacks: list[FeedbackOut] = []
    details: dict | None = None


class AnalysisListItem(BaseModel):
    id: int
    video_id: int
    status: str
    total_score: int | None
    stroke_type: str
    created_at: datetime


class AnalysisPage(BaseModel):
    page: int
    size: int
    total: int
    items: list[AnalysisListItem]


class StatPoint(BaseModel):
    analysis_id: int
    date: datetime
    value: float | None
    score: int | None


class StatsOut(BaseModel):
    total_score: list[StatPoint]
    metrics: dict[str, list[StatPoint]]


# ---------- 기준 스윙 ----------
class ReferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    stroke_type: str
    dominant_hand: str
    metric_ranges: dict | None
    is_active: bool


class ReferenceDetail(ReferenceOut):
    motion: dict | None = None
