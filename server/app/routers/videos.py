"""영상 업로드·등록·삭제와 분석 요청.

앱 흐름 (기획서 8장):
  1. POST /videos/upload-url  → 영상 크기를 알리고 임시 업로드 URL 받기 (너무 크면 여기서 거절)
  2. 그 URL 로 영상을 PUT (서버를 거치지 않고 MinIO/S3 로 바로)
  3. POST /videos             → 업로드 완료 등록
  4. POST /videos/{id}/analyses → 분석 요청 (큐에 들어감)
  5. GET /analyses/{id}       → status 가 done 이 될 때까지 몇 초마다 확인

시험용 지름길: POST /videos/upload 에 파일을 바로 올리면 1~4를 한 번에 한다.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from app.config import get_settings
from app.deps import DbDep, StorageDep, UserDep
from app.models import Analysis, User, Video
from app.routers.analyses import analysis_out
from app.schemas import AnalysisOut, UploadUrlIn, UploadUrlOut, VideoIn, VideoOut
from app.services.queue import enqueue_analysis

log = logging.getLogger(__name__)
router = APIRouter(prefix="/videos", tags=["videos"])

VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".m4v"}
PRESIGN_SECONDS = 900


def new_video_key(user_id: int, filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in VIDEO_EXTS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"영상 파일만 올릴 수 있어요 ({', '.join(sorted(VIDEO_EXTS))})")
    return f"videos/{user_id}/{uuid.uuid4().hex}{ext}"


def video_out(v: Video) -> VideoOut:
    out = VideoOut.model_validate(v)
    out.analysis_id = v.analysis.id if v.analysis else None
    return out


def own_video(db: DbDep, user: User, video_id: int) -> Video:
    v = db.get(Video, video_id)
    if v is None or v.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "영상을 찾을 수 없어요")
    return v


def start_analysis(db: DbDep, video: Video) -> Analysis:
    """분석 행을 만들거나(이미 있으면 초기화) 큐에 넣는다."""
    a = video.analysis
    if a is not None and a.status in ("queued", "processing"):
        return a
    if a is None:
        a = Analysis(video=video)
        db.add(a)
    else:  # 다시 분석
        a.metrics.clear()
        a.feedbacks.clear()
        a.total_score = a.impact_frame = a.error_message = None
        a.started_at = a.finished_at = None
    a.status = "queued"
    db.commit()
    try:
        enqueue_analysis(a.id)
    except Exception as e:  # 큐(Redis)가 꺼져 있으면 '대기 중'으로 영원히 남지 않게 실패로 바꾼다
        log.exception("분석 %s 을 큐에 넣지 못함", a.id)
        a.status = "failed"
        a.error_message = "분석 서버가 잠시 쉬고 있어요. 조금 뒤에 다시 해 주세요"
        db.commit()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, a.error_message) from e
    db.refresh(a)
    return a


@router.post("/upload-url", response_model=UploadUrlOut)
def upload_url(body: UploadUrlIn, user: UserDep, storage: StorageDep) -> UploadUrlOut:
    key = new_video_key(user.id, body.filename)
    limit_mb = get_settings().max_upload_mb
    if body.size > limit_mb * 1024 * 1024:  # 올리기 전에 거절
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"영상은 {limit_mb}MB 까지 올릴 수 있어요")
    # 크기도 같이 서명해서, 말한 크기와 다른 파일은 저장소가 받지 않는다
    url = storage.presigned_put_url(key, body.content_type, body.size, PRESIGN_SECONDS)
    return UploadUrlOut(upload_url=url, storage_path=key, headers={"Content-Type": body.content_type},
                        expires_in=PRESIGN_SECONDS)


@router.post("", response_model=VideoOut, status_code=status.HTTP_201_CREATED)
def register_video(body: VideoIn, user: UserDep, db: DbDep, storage: StorageDep) -> VideoOut:
    if not body.storage_path.startswith(f"videos/{user.id}/"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "업로드 URL 로 받은 storage_path 를 넣어 주세요")
    size = storage.size(body.storage_path)
    if size is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "저장소에 영상이 없어요. 업로드가 끝났는지 확인해 주세요")
    limit_mb = get_settings().max_upload_mb
    if size > limit_mb * 1024 * 1024:
        storage.delete(body.storage_path)
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"영상은 {limit_mb}MB 까지 올릴 수 있어요")
    v = Video(user_id=user.id, source=body.source, stroke_type=body.stroke_type,
              storage_path=body.storage_path, setup_check=body.setup_check)
    db.add(v)
    db.commit()
    db.refresh(v)
    return video_out(v)


@router.post("/upload", response_model=AnalysisOut, status_code=status.HTTP_202_ACCEPTED)
def upload_and_analyze(
    user: UserDep,
    db: DbDep,
    storage: StorageDep,
    file: Annotated[UploadFile, File(description="스윙 영상 (측면, 포핸드)")],
    source: Annotated[str, Form()] = "upload",
) -> AnalysisOut:
    """시험용 지름길: 영상을 서버로 바로 올리고 분석까지 요청한다."""
    key = new_video_key(user.id, file.filename or "swing.mp4")
    limit = get_settings().max_upload_mb * 1024 * 1024
    if file.size is not None and file.size > limit:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"영상은 {limit // 1024 // 1024}MB 까지 올릴 수 있어요")
    storage.upload_fileobj(file.file, key, file.content_type or "video/mp4")
    v = Video(user_id=user.id, source="camera" if source == "camera" else "upload",
              stroke_type="forehand", storage_path=key)
    db.add(v)
    db.commit()
    a = start_analysis(db, v)
    return analysis_out(a, storage)


@router.get("/{video_id}", response_model=VideoOut)
def get_video(video_id: int, user: UserDep, db: DbDep) -> VideoOut:
    return video_out(own_video(db, user, video_id))


@router.post("/{video_id}/analyses", response_model=AnalysisOut, status_code=status.HTTP_202_ACCEPTED)
def request_analysis(video_id: int, user: UserDep, db: DbDep, storage: StorageDep) -> AnalysisOut:
    a = start_analysis(db, own_video(db, user, video_id))
    return analysis_out(a, storage)


@router.delete("/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_video(video_id: int, user: UserDep, db: DbDep, storage: StorageDep) -> None:
    v = own_video(db, user, video_id)
    keys = [v.storage_path]
    if v.analysis:
        keys += [k for k in (v.analysis.keypoints_path, v.analysis.result_video_path) if k]
    db.delete(v)
    db.commit()
    for key in keys:
        try:
            storage.delete(key)
        except Exception:  # 파일이 이미 없어도 DB 삭제는 끝난 것으로 본다
            pass
