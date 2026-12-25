"""판정과 점수 (분석 파이프라인 5단계, 기획서 7-4).

- 목표 수준 범위 안이면 100점.
- 범위 밖이면 벗어난 정도를 범위 폭으로 나눠 깎는다. 범위 폭만큼 벗어나면 0점.
- 총점 = 지표 점수를 중요도(SHAP 평균)로 가중 평균.

기준 범위는 models/standards_{버전}.json 에서 읽는다.
- v3 (지금 사용): 알카라스 스윙 = 100점, 슬로모션 + 보통 속도 (training/pro_reference.py)
- v2: 알카라스 슬로모션 2개만. 팔꿈치·타점을 재는 방법이 달라 지금 코드와 맞지 않는다
- v1: 실력별 임시 기준 (training/standards.py)
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

LEVELS = ("beginner", "intermediate", "advanced")
LEVEL_KO = {"beginner": "초급", "intermediate": "중급", "advanced": "상급", "pro": "프로"}

# 결과 화면에 보이는 핵심 지표 5개 (F3). 키 = 특징값 이름
CORE_METRICS: dict[str, str] = {
    "knee_angle_impact": "무릎 굽힘",
    "elbow_angle_impact": "팔꿈치 각도",
    "shoulder_rotation_impact": "어깨 회전",
    "contact_point": "타점",
    "follow_through_height": "팔로스루",
}
CORE_PREFIX = "core_"  # data/features.csv 에서 채점용 값(SwingData.core)의 열 이름 앞에 붙인다
CORE_COLUMNS: list[str] = [CORE_PREFIX + c for c in CORE_METRICS]

STANDARDS_VERSION = "v3"  # 채점에 쓰는 기준·모범 동작 버전
DEFAULT_STANDARDS_PATH = (
    Path(__file__).resolve().parent.parent / "models" / f"standards_{STANDARDS_VERSION}.json"
)


@dataclass
class MetricScore:
    code: str
    name: str
    value: float | None
    min: float
    max: float
    score: float | None  # 0~100, 값이 없으면 None
    deviation: float  # 범위 밖으로 벗어난 정도 / 범위 폭 (안이면 0)
    direction: str  # "ok" | "low" (범위보다 작음) | "high" (범위보다 큼) | "missing"
    weight: float


@dataclass
class ScoreResult:
    target_level: str
    total: float | None
    metrics: list[MetricScore] = field(default_factory=list)
    standards_version: str = ""
    provisional: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def load_standards(path: str | Path = DEFAULT_STANDARDS_PATH) -> dict:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"기준 파일이 없습니다: {path}\n먼저 training/standards.py 를 실행하세요."
        )
    return json.loads(path.read_text(encoding="utf-8"))


def next_level(level: str) -> str:
    """'한 단계 위' 수준. 상급(·프로)은 상급 유지."""
    if level not in LEVELS:
        return "advanced"
    return LEVELS[min(LEVELS.index(level) + 1, len(LEVELS) - 1)]


def pick_target_level(user_level: str, standards: dict, target: str | None = None) -> str:
    """비교할 기준 수준을 고른다.

    기본은 한 단계 위. 그 수준 기준이 아직 없으면(예: 임시 기준에 중급이 없음)
    그보다 위 수준 중 있는 것, 그것도 없으면 가장 높은 수준을 쓴다.
    프로 기준 하나만 있는 파일(v3)이면 실력과 상관없이 프로와 비교한다.
    """
    available = standards.get("levels", {})
    if not available:
        raise ValueError("기준 파일에 수준별 범위가 없습니다")
    wanted = target or next_level(user_level)
    if wanted in available:
        return wanted
    order = list(LEVELS)
    start = order.index(wanted) if wanted in order else 0
    for lv in order[start:]:
        if lv in available:
            return lv
    for lv in reversed(order):
        if lv in available:
            return lv
    return next(iter(available))


def score_metric(value: float | None, lo: float, hi: float) -> tuple[float | None, float, str]:
    """(점수, 벗어난 정도, 방향). 범위 폭만큼 벗어나면 0점."""
    if value is None or not np.isfinite(value):
        return None, 0.0, "missing"
    width = max(hi - lo, 1e-6)
    if value < lo:
        dev, direction = (lo - value) / width, "low"
    elif value > hi:
        dev, direction = (value - hi) / width, "high"
    else:
        return 100.0, 0.0, "ok"
    return round(max(0.0, 100.0 * (1.0 - dev)), 1), float(dev), direction


def score_swing(
    features: dict[str, float],
    standards: dict,
    user_level: str = "beginner",
    target: str | None = None,
    metrics: dict[str, str] = CORE_METRICS,
) -> ScoreResult:
    """스윙 특징값을 목표 수준 기준 범위와 비교해 지표 점수와 총점을 낸다."""
    level = pick_target_level(user_level, standards, target)
    ranges = standards["levels"][level]["metrics"]
    weights = standards.get("weights", {})
    result = ScoreResult(
        target_level=level,
        total=None,
        standards_version=str(standards.get("version", "")),
        provisional=bool(standards.get("provisional", False)),
    )
    total_w = total = 0.0
    for code, name in metrics.items():
        if code not in ranges:
            continue
        lo, hi = float(ranges[code]["min"]), float(ranges[code]["max"])
        raw = features.get(code)
        value = None if raw is None or not np.isfinite(raw) else float(raw)
        score, dev, direction = score_metric(value, lo, hi)
        w = float(weights.get(code, 1.0))
        result.metrics.append(MetricScore(code, name, value, lo, hi, score, dev, direction, w))
        if score is not None:
            total += score * w
            total_w += w
    if total_w > 0:
        result.total = round(total / total_w, 1)
    return result
