"""지표 계산 (분석 파이프라인 4단계).

각도 공식은 app/src/utils/angle.ts 와 반드시 같아야 한다 (CLAUDE.md).
  점 A-B-C에서 B의 각도: θ = arccos( (BA·BC) / (|BA||BC|) ), 단위 도(°)
같은 입력에 같은 값이 나오는지는 analysis/tests/angle_cases.json 으로 확인한다.

좌표는 오른손잡이 기준이다 (왼손잡이는 preprocess 에서 좌우 반전).
"""

from __future__ import annotations

import numpy as np

from analysis.landmarks import (
    LEFT_ANKLE,
    LEFT_HIP,
    LEFT_KNEE,
    LEFT_SHOULDER,
    RIGHT_ANKLE,
    RIGHT_ELBOW,
    RIGHT_HIP,
    RIGHT_KNEE,
    RIGHT_SHOULDER,
    RIGHT_WRIST,
)
from analysis.swing_detector import SwingPhases, torso_length, wrist_velocity

X, Y, Z = 0, 1, 2


def angle_3pt(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """점 A-B-C에서 B의 각도(도). 배열이면 마지막 축을 좌표로 보고 한꺼번에 계산.

    길이가 0인 변이 있으면 NaN.
    """
    a, b, c = (np.asarray(p, dtype=float) for p in (a, b, c))
    ba = a - b
    bc = c - b
    norm = np.linalg.norm(ba, axis=-1) * np.linalg.norm(bc, axis=-1)
    dot = np.sum(ba * bc, axis=-1)
    with np.errstate(invalid="ignore", divide="ignore"):
        cos = np.where(norm > 0, dot / norm, np.nan)
    return np.degrees(np.arccos(np.clip(cos, -1.0, 1.0)))


def line_angle_diff(p1: np.ndarray, p2: np.ndarray, q1: np.ndarray, q2: np.ndarray) -> np.ndarray:
    """선 p1→p2 와 선 q1→q2 가 이루는 각도 차이(도, 0~180). 2D 좌표."""
    u = np.asarray(p2, float) - np.asarray(p1, float)
    v = np.asarray(q2, float) - np.asarray(q1, float)
    diff = np.degrees(np.arctan2(u[..., 1], u[..., 0]) - np.arctan2(v[..., 1], v[..., 0]))
    diff = (diff + 180.0) % 360.0 - 180.0
    return np.abs(diff)


# ---------- 프레임별 각도 곡선 (DTW 비교에도 사용) ----------

def knee_angle(landmarks: np.ndarray) -> np.ndarray:
    """무릎 굽힘: 엉덩이-무릎-발목 각도. 두 다리 중 더 굽힌 쪽(작은 값). 180°=쭉 편 다리."""
    xy = landmarks[..., :2]
    right = angle_3pt(xy[:, RIGHT_HIP], xy[:, RIGHT_KNEE], xy[:, RIGHT_ANKLE])
    left = angle_3pt(xy[:, LEFT_HIP], xy[:, LEFT_KNEE], xy[:, LEFT_ANKLE])
    return np.fmin(right, left)


def elbow_angle(landmarks: np.ndarray) -> np.ndarray:
    """팔꿈치 각도: 치는 팔(오른팔) 어깨-팔꿈치-손목. 180°=쭉 편 팔."""
    xy = landmarks[..., :2]
    return angle_3pt(xy[:, RIGHT_SHOULDER], xy[:, RIGHT_ELBOW], xy[:, RIGHT_WRIST])


def shoulder_rotation(landmarks: np.ndarray) -> np.ndarray:
    """어깨 회전: 양 어깨 선과 양 엉덩이 선의 각도 차이(도).

    측면 촬영에서는 몸통 회전이 화면 안쪽(깊이) 방향으로 일어나므로,
    위에서 내려다본 평면(x, z)에서 두 선의 각도를 비교한다.
    """
    xz = landmarks[..., [X, Z]]
    return line_angle_diff(
        xz[:, LEFT_SHOULDER], xz[:, RIGHT_SHOULDER], xz[:, LEFT_HIP], xz[:, RIGHT_HIP]
    )


def trunk_lean(landmarks: np.ndarray) -> np.ndarray:
    """몸통 기울기: 골반 중심→어깨 중심 선이 수직에서 기운 각도(도). 0 = 똑바로 섬."""
    xy = landmarks[..., :2]
    shoulder = (xy[:, LEFT_SHOULDER] + xy[:, RIGHT_SHOULDER]) / 2
    hip = (xy[:, LEFT_HIP] + xy[:, RIGHT_HIP]) / 2
    d = shoulder - hip
    return np.degrees(np.arctan2(np.abs(d[:, 0]), -d[:, 1]))


def angle_series(landmarks: np.ndarray) -> dict[str, np.ndarray]:
    """프레임별 각도 곡선 3개."""
    return {
        "knee_angle": knee_angle(landmarks),
        "elbow_angle": elbow_angle(landmarks),
        "shoulder_rotation": shoulder_rotation(landmarks),
    }


# ---------- 임팩트 관련 지표 ----------

def contact_point(landmarks: np.ndarray, fps: float, impact: int) -> float:
    """타점 위치: 임팩트 때 손목이 앞발(왼발목)보다 얼마나 앞에 있는지 / 몸통 길이.

    '앞'은 임팩트 순간 손목이 움직이는 가로 방향. 양수 = 앞발보다 앞에서 맞힘.
    """
    direction = np.sign(wrist_velocity(landmarks, fps)[impact, X]) or 1.0
    ahead = (landmarks[impact, RIGHT_WRIST, X] - landmarks[impact, LEFT_ANKLE, X]) * direction
    return float(ahead / torso_length(landmarks))


AFTER_IMPACT_FRAMES = 3


def after_impact(series: np.ndarray, impact: int) -> float:
    """임팩트 바로 다음 3프레임의 가운데 값. 치는 팔의 각도·위치는 이렇게 잰다.

    보통 속도(30fps) 영상은 팔이 한 프레임에 몸통 길이의 절반 이상 움직인다. 이동 평균을 거친 좌표의
    임팩트 한 프레임만 보면 팔이 접힌 것처럼(예: 실제 160° → 60°) 나온다. 그래서 series 는 이동 평균 전 좌표로
    만들고, 팔이 다 나온 직후를 여러 프레임 본다. 알카라스 슬로모션·보통 속도 영상에서 비슷한 값이 나왔다.
    """
    window = series[impact + 1 : impact + 1 + AFTER_IMPACT_FRAMES]
    if not np.isfinite(window).any():
        window = series[impact : impact + 1]
    return float(np.nanmedian(window)) if np.isfinite(window).any() else float("nan")


def arm_metrics(sharp: np.ndarray, landmarks: np.ndarray, fps: float, impact: int) -> dict[str, float]:
    """채점용 팔꿈치 각도와 타점. sharp: 이동 평균 전 좌표, landmarks: 이동 평균한 좌표."""
    direction = np.sign(wrist_velocity(landmarks, fps)[impact, X]) or 1.0
    ahead = (sharp[:, RIGHT_WRIST, X] - sharp[:, LEFT_ANKLE, X]) * direction / torso_length(landmarks)
    return {
        "elbow_angle_impact": round(after_impact(elbow_angle(sharp), impact), 1),
        "contact_point": round(after_impact(ahead, impact), 3),
    }


def follow_through_height(landmarks: np.ndarray, impact: int, follow_end: int) -> float:
    """팔로스루: 임팩트 뒤 손목이 반대쪽(왼쪽) 어깨보다 가장 높이 올라간 정도 / 몸통 길이.

    0 이상이면 반대쪽 어깨 높이까지 올라간 것. 화면 y는 아래로 커지므로 어깨y - 손목y.
    """
    seg = slice(impact, max(follow_end, impact) + 1)
    lift = landmarks[seg, LEFT_SHOULDER, Y] - landmarks[seg, RIGHT_WRIST, Y]
    return float(np.nanmax(lift) / torso_length(landmarks))


def compute_metrics(landmarks: np.ndarray, fps: float, phases: SwingPhases) -> dict:
    """스윙 하나의 지표를 구간별로 계산한다.

    반환 예:
      {"knee_angle": {"backswing": 140.2, "impact": 150.1, "follow_through": 160.0},
       "elbow_angle": {...}, "shoulder_rotation": {...},
       "contact_point": 0.35, "follow_through_height": 0.2, "follow_through_ok": True}
    """
    series = angle_series(landmarks)
    frames = {
        "backswing": phases.backswing_end,
        "impact": phases.impact,
        "follow_through": phases.follow_end,
    }
    result: dict = {
        name: {phase: _round(values[f]) for phase, f in frames.items()}
        for name, values in series.items()
    }
    result["contact_point"] = _round(contact_point(landmarks, fps, phases.impact), 3)
    height = follow_through_height(landmarks, phases.impact, phases.follow_end)
    result["follow_through_height"] = _round(height, 3)
    result["follow_through_ok"] = bool(height >= 0)
    return result


def _round(value: float, digits: int = 1) -> float | None:
    value = float(value)
    return round(value, digits) if np.isfinite(value) else None
