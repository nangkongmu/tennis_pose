"""촬영 조건 검사 (기획서 F1 실시간 촬영 가이드, F2 업로드 사전 검사).

사진 한 장(또는 영상 앞부분 프레임)의 관절로 아래 3가지를 본다.
폰 수평·흔들림은 폰 센서로만 알 수 있어서 앱(app/src/camera/setupChecker.ts)이 본다.

| 항목      | 판단 기준                               | 실패 시 안내                    |
|-----------|-----------------------------------------|---------------------------------|
| 전신 노출 | 머리·양 발목 신뢰도 0.6 이상            | 전신이 나오게 뒤로 가세요       |
| 측면 촬영 | 좌우 어깨 가로 간격 ÷ 몸통 길이 < 0.3   | 옆으로 서 주세요                |
| 거리      | 사람 키가 화면 높이의 50~80%            | 조금 더 가까이/멀리             |

관절은 (33, 4) 배열: x, y(픽셀), z, 신뢰도. pose_extractor 와 같은 모양이다.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from analysis.landmarks import (
    LEFT_ANKLE,
    LEFT_EYE,
    LEFT_FOOT_INDEX,
    LEFT_HEEL,
    LEFT_HIP,
    LEFT_SHOULDER,
    NOSE,
    RIGHT_ANKLE,
    RIGHT_EYE,
    RIGHT_FOOT_INDEX,
    RIGHT_HEEL,
    RIGHT_HIP,
    RIGHT_SHOULDER,
)

VISIBILITY_MIN = 0.6
SIDE_RATIO_MAX = 0.3
HEIGHT_RATIO_MIN = 0.5
HEIGHT_RATIO_MAX = 0.8
# 눈~발끝 길이는 실제 키보다 조금 짧다 (정수리가 빠짐). 키 ≈ 눈~발 × 1.06
HEAD_TOP_FACTOR = 1.06


@dataclass
class Check:
    code: str          # full_body / side_view / distance
    ok: bool
    value: float | None
    message: str       # 실패 시 안내 (통과면 빈 문자열)


def _vis(lm: np.ndarray, i: int) -> float:
    v = lm[i, 3]
    return 0.0 if np.isnan(v) else float(v)


def check_full_body(lm: np.ndarray) -> Check:
    """머리(코)와 양 발목이 모두 신뢰도 0.6 이상이면 통과."""
    worst = min(_vis(lm, NOSE), _vis(lm, LEFT_ANKLE), _vis(lm, RIGHT_ANKLE))
    ok = worst >= VISIBILITY_MIN
    return Check("full_body", ok, round(worst, 3), "" if ok else "전신이 나오게 뒤로 가세요")


def side_ratio(lm: np.ndarray) -> float | None:
    """좌우 어깨 가로 간격 ÷ 몸통 길이 (어깨 중심~엉덩이 중심). 옆으로 서면 0에 가깝다."""
    ls, rs, lh, rh = lm[LEFT_SHOULDER, :2], lm[RIGHT_SHOULDER, :2], lm[LEFT_HIP, :2], lm[RIGHT_HIP, :2]
    if np.isnan(np.concatenate([ls, rs, lh, rh])).any():
        return None
    torso = float(np.linalg.norm((ls + rs) / 2 - (lh + rh) / 2))
    if torso < 1e-6:
        return None
    return abs(float(ls[0] - rs[0])) / torso


def check_side_view(lm: np.ndarray) -> Check:
    r = side_ratio(lm)
    ok = r is not None and r < SIDE_RATIO_MAX
    return Check("side_view", ok, None if r is None else round(r, 3), "" if ok else "옆으로 서 주세요")


def height_ratio(lm: np.ndarray, image_height: float) -> float | None:
    """사람 키 ÷ 화면 높이. 키는 눈~발(뒤꿈치·발끝 중 가장 아래)에 정수리 몫을 더한 값."""
    top = np.nanmin(lm[[NOSE, LEFT_EYE, RIGHT_EYE], 1])
    feet = lm[[LEFT_ANKLE, RIGHT_ANKLE, LEFT_HEEL, RIGHT_HEEL, LEFT_FOOT_INDEX, RIGHT_FOOT_INDEX], 1]
    if np.isnan(top) or np.isnan(feet).all() or image_height <= 0:
        return None
    return float((np.nanmax(feet) - top) * HEAD_TOP_FACTOR / image_height)


def check_distance(lm: np.ndarray, image_height: float) -> Check:
    r = height_ratio(lm, image_height)
    if r is None:
        return Check("distance", False, None, "전신이 나오게 뒤로 가세요")
    if r < HEIGHT_RATIO_MIN:
        return Check("distance", False, round(r, 3), "조금 더 가까이 와 주세요")
    if r > HEIGHT_RATIO_MAX:
        return Check("distance", False, round(r, 3), "조금 더 멀리 가 주세요")
    return Check("distance", True, round(r, 3), "")


def check_pose(lm: np.ndarray | None, image_height: float) -> dict:
    """관절 하나(사진 한 장)로 촬영 조건 3가지를 본다. 사람이 없으면 모두 실패."""
    if lm is None or np.isnan(lm[:, :2]).all():
        checks = [
            Check("full_body", False, None, "화면 안에 사람이 보이지 않아요"),
            Check("side_view", False, None, "옆으로 서 주세요"),
            Check("distance", False, None, "화면 안에 들어와 주세요"),
        ]
        return {"person": False, "ok": False, "checks": [asdict(c) for c in checks]}
    checks = [check_full_body(lm), check_side_view(lm), check_distance(lm, image_height)]
    return {"person": True, "ok": all(c.ok for c in checks), "checks": [asdict(c) for c in checks]}


def check_sequence(landmarks: np.ndarray, image_height: float, pass_ratio: float = 0.5) -> dict:
    """영상 앞부분 여러 프레임 (F2 업로드 사전 검사용). 항목마다 절반 이상 통과하면 통과."""
    results = [check_pose(f, image_height) for f in landmarks]
    if not results:
        return check_pose(None, image_height)
    out = []
    for k, code in enumerate(("full_body", "side_view", "distance")):
        items = [r["checks"][k] for r in results]
        ok_frac = sum(c["ok"] for c in items) / len(items)
        values = [c["value"] for c in items if c["value"] is not None]
        fail_msgs = [c["message"] for c in items if not c["ok"]]
        ok = ok_frac >= pass_ratio
        out.append({
            "code": code,
            "ok": ok,
            "value": round(float(np.median(values)), 3) if values else None,
            "message": "" if ok else max(set(fail_msgs), key=fail_msgs.count),
        })
    return {"person": any(r["person"] for r in results), "ok": all(c["ok"] for c in out), "checks": out}


def check_video_start(landmarks: np.ndarray, fps: float, image_height: float, seconds: float = 1.0) -> dict:
    """F2 업로드 사전 검사: 영상 앞부분(기본 1초, 스윙 전 준비 자세)으로 촬영 조건을 본다.

    결과 모양은 check_sequence 와 같고, 실패 항목 안내 문장을 모은 warnings 가 붙는다.
    """
    n = max(1, int(round((fps or 30) * seconds)))
    out = check_sequence(landmarks[:n], image_height)
    out["frames"] = int(min(n, len(landmarks)))
    msgs = [c["message"] for c in out["checks"] if not c["ok"] and c["message"]]
    out["warnings"] = list(dict.fromkeys(msgs))  # 같은 문장은 한 번만
    return out


# ---------- 사진 한 장에서 관절 찾기 (MediaPipe IMAGE 모드) ----------
_landmarker = None


def _get_landmarker(model_path: str | Path | None = None):
    """PoseLandmarker 는 만들기 느려서 한 번만 만들어 둔다."""
    global _landmarker
    if _landmarker is None:
        from mediapipe.tasks.python import BaseOptions, vision

        from analysis.pose_extractor import DEFAULT_MODEL_PATH, ensure_model

        options = vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(ensure_model(model_path or DEFAULT_MODEL_PATH))),
            running_mode=vision.RunningMode.IMAGE,
            num_poses=1,
        )
        _landmarker = vision.PoseLandmarker.create_from_options(options)
    return _landmarker


def landmarks_from_image(image_bgr: np.ndarray) -> np.ndarray | None:
    """사진(BGR)에서 관절 (33, 4) 픽셀 좌표. 사람이 없으면 None."""
    import cv2
    import mediapipe as mp

    h, w = image_bgr.shape[:2]
    rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    result = _get_landmarker().detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    if not result.pose_landmarks:
        return None
    lm = np.array([
        (p.x * w, p.y * h, p.z * w, p.visibility if p.visibility is not None else 1.0)
        for p in result.pose_landmarks[0]
    ])
    return lm


def check_image_bytes(data: bytes, max_side: int = 640) -> dict:
    """JPEG/PNG 바이트를 받아 촬영 조건 결과를 돌려준다. 빠르게 하려고 긴 변을 640px로 줄인다."""
    import cv2

    # 빈 파일이면 imdecode 가 cv2.error 를 내므로 먼저 거른다
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
    if img is None:
        raise ValueError("사진을 읽을 수 없어요")
    h, w = img.shape[:2]
    scale = max_side / max(h, w)
    if scale < 1:
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    lm = landmarks_from_image(img)
    result = check_pose(lm, img.shape[0])
    result["image_size"] = [img.shape[1], img.shape[0]]
    # 화면에 스켈레톤을 그릴 수 있게 0~1 비율 좌표도 준다
    result["landmarks"] = None if lm is None else [
        [round(p[0] / img.shape[1], 4), round(p[1] / img.shape[0], 4), round(float(p[3]), 3)] for p in lm
    ]
    return result
