"""관절별 세부 분석: 관절 12곳의 각도를 백스윙·임팩트·팔로스루 때 각각 잰다.

총점과 피드백에는 쓰지 않고, 결과 화면에서 '어느 관절이 언제 다른지'를 보여 주는 용도다.
좌표는 metrics.py 와 같이 오른손잡이 기준이다 (왼손잡이는 preprocess 에서 좌우 반전).
그래서 오른쪽 = 치는 팔·뒷다리, 왼쪽 = 반대 팔·앞다리.

각도를 재는 점이 잘 안 보이는 순간(신뢰도 0.5 미만)은 추측하지 않고 값을 비운다.
"""

from __future__ import annotations

import numpy as np

from analysis import landmarks as L
from analysis.metrics import after_impact, angle_3pt, trunk_lean
from analysis.pose_extractor import CONFIDENCE_THRESHOLD
from analysis.scoring import score_metric
from analysis.swing_detector import SwingPhases

PHASE_KO = {"backswing": "백스윙", "impact": "임팩트", "follow_through": "팔로스루"}
STATUS_KO = {"ok": "비슷", "slight": "조금 다름", "big": "많이 다름", "unknown": ""}
BIG_DEVIATION = 0.5  # 기준 범위 폭의 절반보다 더 벗어나면 '많이 다름'

# 코드: (이름, 점 A, 점 B, 점 C). B의 각도를 잰다
JOINT_POINTS: dict[str, tuple[str, int, int, int]] = {
    "hit_shoulder": ("치는 팔 어깨", L.RIGHT_HIP, L.RIGHT_SHOULDER, L.RIGHT_ELBOW),
    "hit_elbow": ("치는 팔 팔꿈치", L.RIGHT_SHOULDER, L.RIGHT_ELBOW, L.RIGHT_WRIST),
    "hit_wrist": ("치는 팔 손목", L.RIGHT_ELBOW, L.RIGHT_WRIST, L.RIGHT_INDEX),
    "off_shoulder": ("반대 팔 어깨", L.LEFT_HIP, L.LEFT_SHOULDER, L.LEFT_ELBOW),
    "off_elbow": ("반대 팔 팔꿈치", L.LEFT_SHOULDER, L.LEFT_ELBOW, L.LEFT_WRIST),
    "front_hip": ("앞다리 골반", L.LEFT_SHOULDER, L.LEFT_HIP, L.LEFT_KNEE),
    "back_hip": ("뒷다리 골반", L.RIGHT_SHOULDER, L.RIGHT_HIP, L.RIGHT_KNEE),
    "front_knee": ("앞다리 무릎", L.LEFT_HIP, L.LEFT_KNEE, L.LEFT_ANKLE),
    "back_knee": ("뒷다리 무릎", L.RIGHT_HIP, L.RIGHT_KNEE, L.RIGHT_ANKLE),
    "front_ankle": ("앞다리 발목", L.LEFT_KNEE, L.LEFT_ANKLE, L.LEFT_FOOT_INDEX),
    "back_ankle": ("뒷다리 발목", L.RIGHT_KNEE, L.RIGHT_ANKLE, L.RIGHT_FOOT_INDEX),
}
TRUNK_POINTS = (L.LEFT_SHOULDER, L.RIGHT_SHOULDER, L.LEFT_HIP, L.RIGHT_HIP)
JOINT_KO: dict[str, str] = {**{c: v[0] for c, v in JOINT_POINTS.items()}, "trunk": "몸통 기울기"}

FAST_JOINTS = ("hit_shoulder", "hit_elbow", "hit_wrist")  # 임팩트 때 너무 빨라 따로 재는 관절

JOINT_NAMES: list[str] = [f"{c}_{p}" for c in JOINT_KO for p in PHASE_KO]
JOINT_PREFIX = "joint_"  # data/features.csv 열 이름 앞에 붙인다 (특징값과 구분)
JOINT_COLUMNS: list[str] = [JOINT_PREFIX + n for n in JOINT_NAMES]


def joint_series(landmarks: np.ndarray) -> dict[str, np.ndarray]:
    """관절별 프레임 각도 곡선(도). 잘 안 보이는 프레임은 NaN."""
    xy = landmarks[..., :2]
    out = {
        code: _visible_only(angle_3pt(xy[:, a], xy[:, b], xy[:, c]), landmarks, (a, b, c))
        for code, (_, a, b, c) in JOINT_POINTS.items()
    }
    out["trunk"] = _visible_only(trunk_lean(landmarks), landmarks, TRUNK_POINTS)
    return out


def joint_values(
    landmarks: np.ndarray, phases: SwingPhases, sharp: np.ndarray | None = None
) -> dict[str, float]:
    """백스윙 끝·임팩트·팔로스루 끝의 관절 각도. 이름은 JOINT_NAMES 순서.

    sharp(이동 평균 전 좌표)를 주면 치는 팔의 임팩트 값은 metrics.after_impact 로 잰다.
    """
    frames = {
        "backswing": phases.backswing_end,
        "impact": phases.impact,
        "follow_through": phases.follow_end,
    }
    series = joint_series(landmarks)
    values = {f"{c}_{p}": round(float(series[c][f]), 1) for c in JOINT_KO for p, f in frames.items()}
    if sharp is not None:
        fast = joint_series(sharp)
        values |= {f"{c}_impact": round(after_impact(fast[c], phases.impact), 1) for c in FAST_JOINTS}
    return values


def compare_joints(values: dict[str, float], ranges: dict[str, dict]) -> list[dict]:
    """관절별 각도를 기준 범위와 비교한다. ranges: 기준 파일의 levels.{수준}.joints.

    status: ok(범위 안) / slight(조금 벗어남) / big(많이 벗어남) / unknown(안 보이거나 기준 없음)
    direction: 범위보다 작으면 low, 크면 high
    """
    result = []
    for code, name in JOINT_KO.items():
        phases = {}
        for p in PHASE_KO:
            v = values.get(f"{code}_{p}", float("nan"))
            r = ranges.get(f"{code}_{p}")
            cell = {
                "value": float(v) if np.isfinite(v) else None,
                "min": r["min"] if r else None,
                "max": r["max"] if r else None,
                "status": "unknown",
                "direction": None,
            }
            if r and cell["value"] is not None:
                _, deviation, direction = score_metric(v, r["min"], r["max"])
                if direction == "ok":
                    cell["status"] = "ok"
                else:
                    cell["status"] = "big" if deviation > BIG_DEVIATION else "slight"
                    cell["direction"] = direction
            phases[p] = cell
        result.append({"code": code, "name": name, "phases": phases})
    return result


def _visible_only(values: np.ndarray, landmarks: np.ndarray, points: tuple[int, ...]) -> np.ndarray:
    seen = np.all(landmarks[:, list(points), 3] >= CONFIDENCE_THRESHOLD, axis=1)
    return np.where(seen, values, np.nan)
