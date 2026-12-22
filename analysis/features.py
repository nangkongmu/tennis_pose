"""특징값 만들기 (학습·서비스 공통 전처리, 기획서 7-2).

영상 1개의 관절 좌표 → 보정 → 스윙 구간 → 특징값 약 30개.
학습(training/features.py)과 서비스(analysis/coach.py)가 **이 파일을 똑같이** 쓴다.

- normalize_landmarks: 골반 중심을 원점으로, 몸통 길이로 나눠 키 차이를 없앤다.
- resample: 스윙 구간을 60프레임으로 길이를 맞춘다.
- swing_features: 특징값 사전 + 스윙 구간 + 60프레임 각도 곡선.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from analysis.landmarks import (
    LEFT_ANKLE,
    LEFT_HIP,
    RIGHT_ANKLE,
    RIGHT_HIP,
    RIGHT_WRIST,
)
from analysis.joints import joint_values
from analysis.metrics import angle_series, arm_metrics, compute_metrics, trunk_lean
from analysis.pose_extractor import PoseSequence, preprocess
from analysis.scoring import CORE_METRICS
from analysis.swing_detector import SwingPhases, detect_hitting_hand, detect_swing, torso_length

SWING_FRAMES = 60
PHASES = ("backswing", "impact", "follow_through")
ANGLES = ("knee_angle", "elbow_angle", "shoulder_rotation")

# 특징값 이름 순서 (학습 모델 입력 순서와 같다)
FEATURE_NAMES: list[str] = (
    [f"{a}_{p}" for a in ANGLES for p in PHASES]
    + [
        "contact_point",
        "follow_through_height",
        "peak_wrist_speed",
        "backswing_time",
        "forward_swing_time",
        "follow_through_time",
        "knee_angle_min",
        "knee_angle_range",
        "elbow_angle_min",
        "elbow_angle_max",
        "shoulder_rotation_max",
        "shoulder_rotation_range",
        "elbow_speed_max",
        "trunk_lean_impact",
        "stance_width_impact",
        "wrist_height_impact",
        "wrist_path_length",
    ]
)

# 화면·출력용 한국어 이름
FEATURE_KO: dict[str, str] = {
    **{
        f"{a}_{p}": f"{pk} {ak}"
        for a, ak in (("knee_angle", "무릎 굽힘"), ("elbow_angle", "팔꿈치 각도"), ("shoulder_rotation", "어깨 회전"))
        for p, pk in (("backswing", "백스윙"), ("impact", "임팩트"), ("follow_through", "팔로스루"))
    },
    "contact_point": "타점",
    "follow_through_height": "팔로스루 높이",
    "peak_wrist_speed": "손목 최고 속도",
    "backswing_time": "백스윙 시간",
    "forward_swing_time": "앞으로 휘두르는 시간",
    "follow_through_time": "팔로스루 시간",
    "knee_angle_min": "가장 많이 굽힌 무릎 각도",
    "knee_angle_range": "무릎 움직임 폭",
    "elbow_angle_min": "가장 많이 굽힌 팔꿈치 각도",
    "elbow_angle_max": "가장 많이 편 팔꿈치 각도",
    "shoulder_rotation_max": "최대 어깨 회전",
    "shoulder_rotation_range": "어깨 회전 폭",
    "elbow_speed_max": "팔꿈치 펴는 속도",
    "trunk_lean_impact": "임팩트 몸통 기울기",
    "stance_width_impact": "임팩트 발 간격",
    "wrist_height_impact": "임팩트 손목 높이",
    "wrist_path_length": "손목 이동 거리",
}


@dataclass
class SwingData:
    """영상 1개 분석 결과 (특징값 + 비교용 곡선)."""

    hand: str
    phases: SwingPhases
    features: dict[str, float]
    curves: dict[str, np.ndarray]  # 각도 곡선, 각각 SWING_FRAMES 길이
    pose: np.ndarray  # 정규화된 스윙 관절 좌표 (SWING_FRAMES, 33, 2) - 모범 동작 재생용
    # 채점용 지표 (scoring.CORE_METRICS). 팔꿈치·타점만 features 와 다르게 잰다 (metrics.arm_metrics).
    # features 는 이미 학습한 실력 모델의 입력이라 재는 방법을 바꾸지 않는다.
    core: dict[str, float]
    joints: dict[str, float]  # 관절별 세부 각도, 이름 "{관절}_{구간}" (analysis/joints.py)


def normalize_landmarks(landmarks: np.ndarray) -> np.ndarray:
    """골반 중심을 원점으로 옮기고 몸통 길이로 나눈다. (프레임, 33, 2) x, y만 반환."""
    xy = landmarks[..., :2].astype(float)
    pelvis = (xy[:, LEFT_HIP] + xy[:, RIGHT_HIP]) / 2
    return (xy - pelvis[:, None, :]) / torso_length(landmarks)


def resample(values: np.ndarray, length: int = SWING_FRAMES) -> np.ndarray:
    """첫 축(프레임)을 length 개로 늘리거나 줄인다 (선형 보간). NaN은 앞뒤 값으로 채운다."""
    values = np.asarray(values, dtype=float)
    n = values.shape[0]
    flat = values.reshape(n, -1)
    src = np.linspace(0.0, 1.0, n) if n > 1 else np.zeros(1)
    dst = np.linspace(0.0, 1.0, length)
    out = np.empty((length, flat.shape[1]))
    for k in range(flat.shape[1]):
        col = flat[:, k]
        good = np.isfinite(col)
        if not good.any():
            out[:, k] = np.nan
        elif n == 1:
            out[:, k] = col[0]
        else:
            out[:, k] = np.interp(dst, src[good], col[good])
    return out.reshape((length,) + values.shape[1:])


def swing_features_from_landmarks(
    landmarks: np.ndarray, fps: float, hand: str = "right", sharp: np.ndarray | None = None
) -> SwingData:
    """보정·오른손잡이 기준으로 맞춘 좌표에서 특징값을 계산한다. sharp: 이동 평균만 안 한 같은 좌표."""
    sharp = landmarks if sharp is None else sharp
    phases = detect_swing(landmarks, fps)
    metrics = compute_metrics(landmarks, fps, phases)
    series = angle_series(landmarks)
    torso = torso_length(landmarks)
    s, b, i, e = phases.backswing_start, phases.backswing_end, phases.impact, phases.follow_end
    swing = slice(s, max(e, s + 1) + 1)

    f: dict[str, float] = {}
    for a in ANGLES:
        for p in PHASES:
            v = metrics[a][p]
            f[f"{a}_{p}"] = np.nan if v is None else float(v)
    f["contact_point"] = _num(metrics["contact_point"])
    f["follow_through_height"] = _num(metrics["follow_through_height"])
    f["peak_wrist_speed"] = float(phases.peak_speed)
    f["backswing_time"] = (b - s) / fps
    f["forward_swing_time"] = (i - b) / fps
    f["follow_through_time"] = (e - i) / fps

    knee, elbow, shoulder = (series[a][swing] for a in ANGLES)
    f["knee_angle_min"] = _nanstat(np.nanmin, knee)
    f["knee_angle_range"] = _nanstat(np.nanmax, knee) - f["knee_angle_min"]
    f["elbow_angle_min"] = _nanstat(np.nanmin, elbow)
    f["elbow_angle_max"] = _nanstat(np.nanmax, elbow)
    f["shoulder_rotation_max"] = _nanstat(np.nanmax, shoulder)
    f["shoulder_rotation_range"] = f["shoulder_rotation_max"] - _nanstat(np.nanmin, shoulder)
    f["elbow_speed_max"] = (
        _nanstat(np.nanmax, np.abs(np.diff(elbow)) * fps) if len(elbow) > 1 else 0.0
    )
    f["trunk_lean_impact"] = float(trunk_lean(landmarks)[i])
    ankles = landmarks[i, [LEFT_ANKLE, RIGHT_ANKLE], :2]
    f["stance_width_impact"] = float(np.linalg.norm(ankles[0] - ankles[1]) / torso)
    hip_y = (landmarks[i, LEFT_HIP, 1] + landmarks[i, RIGHT_HIP, 1]) / 2
    f["wrist_height_impact"] = float((hip_y - landmarks[i, RIGHT_WRIST, 1]) / torso)
    path = np.diff(landmarks[swing, RIGHT_WRIST, :2], axis=0)
    f["wrist_path_length"] = float(np.nansum(np.linalg.norm(path, axis=1)) / torso)

    curves = {a: resample(series[a][swing]) for a in ANGLES}
    pose = resample(normalize_landmarks(landmarks)[swing])
    return SwingData(
        hand,
        phases,
        {k: f[k] for k in FEATURE_NAMES},
        curves,
        pose,
        {k: f[k] for k in CORE_METRICS} | arm_metrics(sharp, landmarks, fps, i),
        joint_values(landmarks, phases, sharp),
    )


def swing_features(raw: PoseSequence, hand: str = "auto") -> SwingData:
    """관절 원본 → 보정 → (치는 손 판별·좌우 반전) → 특징값. 학습·서비스 공통 입구."""
    if raw.num_frames < 3:
        raise ValueError("프레임이 너무 적습니다")
    if hand == "auto":
        hand = detect_hitting_hand(preprocess(raw).landmarks, raw.fps)
    seq = preprocess(raw, left_handed=(hand == "left"))
    sharp = preprocess(raw, left_handed=(hand == "left"), smooth_window=1)
    return swing_features_from_landmarks(seq.landmarks, seq.fps, hand, sharp.landmarks)


def _num(v: float | None) -> float:
    return np.nan if v is None else float(v)


def _nanstat(fn, values: np.ndarray) -> float:
    values = np.asarray(values, float)
    return float(fn(values)) if np.isfinite(values).any() else float("nan")
