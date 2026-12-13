"""촬영 조건 검사 (F1 실시간 촬영 가이드).

앱이 카메라 화면을 1초마다 작은 사진으로 찍어 보내면, MediaPipe 로 관절을 찾아
전신 노출·측면·거리 3가지를 판정해 돌려준다. (폰 수평·흔들림은 앱이 센서로 직접 본다)
"""

from __future__ import annotations

import threading
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from analysis import setup_checker
from app.deps import UserDep

router = APIRouter(prefix="/setup-check", tags=["setup-check"])

MAX_BYTES = 3 * 1024 * 1024
# MediaPipe 검출기 하나를 여러 요청이 같이 쓰므로 한 번에 하나씩
_lock = threading.Lock()


@router.post("")
def setup_check(_: UserDep, image: Annotated[UploadFile, File()]) -> dict:
    data = image.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "사진이 너무 커요 (3MB 이하)")
    try:
        with _lock:
            return setup_checker.check_image_bytes(data)
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from e
