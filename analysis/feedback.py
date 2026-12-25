"""피드백 문장 만들기 (분석 파이프라인 7단계, 기획서 7-4). 규칙 문장만 쓴다.

- 비교 기준: 알카라스 스윙 (기준 v3, scoring.pick_target_level). 실력은 말투와 개수에만 쓴다.
- 우선순위 = (기준에서 벗어난 정도) × (지표 중요도, SHAP 평균) × (실력별 우선 지표 가산).
- 개수: 초급 최대 2개, 중급·상급 최대 3개. 상급은 기준 스윙과의 구간별 차이(DTW)를 덧붙인다.
- 말투: 초급은 쉽고 짧게(숫자 없이), 중급은 숫자와 이유, 상급은 정밀한 수치와 기준 범위.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

from analysis.compare import ANGLE_NAMES_KO, PHASE_NAMES_KO, CurveDiff
from analysis.scoring import MetricScore, ScoreResult

MAX_ITEMS = {"beginner": 2, "intermediate": 3, "advanced": 3}

# 실력별로 먼저 챙길 지표 (기획서 7-4: 초급 자세 기본, 중급 힘 전달)
PRIORITY_BOOST = {
    "beginner": {"knee_angle_impact": 1.5, "contact_point": 1.5},
    "intermediate": {"shoulder_rotation_impact": 1.5, "follow_through_height": 1.5},
    "advanced": {},
}
BOOST_THRESHOLD = 0.05  # 이보다 조금 벗어난 건 피드백하지 않는다 (범위 폭의 5%)
DTW_MIN_DIFF = 8.0  # 상급 구간 비교: 평균 차이가 이 각도(°) 이상일 때만 알려 준다

ANGLE_METRICS = {"knee_angle_impact", "elbow_angle_impact", "shoulder_rotation_impact"}

# {v}=내 값, {t}=목표 값(가까운 기준 경계), {d}=차이, {lo}~{hi}=기준 범위
TEMPLATES: dict[str, dict[str, dict[str, str]]] = {
    "knee_angle_impact": {
        "high": {
            "easy": "공을 칠 때 무릎을 조금 더 굽혀 보세요.",
            "detail": "임팩트 때 무릎이 {v}°예요. {t}° 정도로 낮추면 하체 힘을 더 쓸 수 있어요.",
        },
        "low": {
            "easy": "무릎을 너무 많이 굽혔어요. 조금만 펴서 편하게 서 보세요.",
            "detail": "임팩트 때 무릎이 {v}°로 많이 굽어 있어요. {t}° 정도로 펴면 몸이 덜 흔들려요.",
        },
    },
    "elbow_angle_impact": {
        "high": {
            "easy": "공을 칠 때 팔을 너무 쭉 펴지 말고 살짝 여유를 두세요.",
            "detail": "임팩트 때 팔꿈치가 {v}°로 너무 펴져 있어요. {t}° 정도로 여유를 두면 라켓을 다루기 쉬워요.",
        },
        "low": {
            "easy": "공을 칠 때 팔이 몸에 너무 붙어 있어요. 팔을 조금 더 펴 보세요.",
            "detail": "임팩트 때 팔꿈치가 {v}°로 많이 굽어 있어요. {t}° 정도로 펴면 공에 힘이 더 실려요.",
        },
    },
    "shoulder_rotation_impact": {
        "low": {
            "easy": "몸통을 조금 더 돌려서 쳐 보세요.",
            "detail": "임팩트 때 어깨 회전이 {v}°예요. {t}° 정도까지 돌리면 몸통 힘을 더 쓸 수 있어요.",
        },
        "high": {
            "easy": "몸이 너무 많이 돌아갔어요. 공을 칠 때 가슴이 공 쪽을 보게 해 보세요.",
            "detail": "임팩트 때 어깨가 {v}°로 많이 돌아가 있어요. {t}° 정도로 줄이면 방향이 안정돼요.",
        },
    },
    "contact_point": {
        "low": {
            "easy": "공을 몸 앞에서 맞혀 보세요.",
            "detail": "타점이 기준보다 뒤에 있어요 ({v}, 기준 {t} 이상). 공을 반 발 더 앞에서 맞히면 힘이 잘 전달돼요.",
        },
        "high": {
            "easy": "공을 너무 앞에서 치고 있어요. 조금 더 기다렸다가 쳐 보세요.",
            "detail": "타점이 기준보다 너무 앞이에요 ({v}, 기준 {t} 이하). 공이 조금 더 올 때까지 기다려 보세요.",
        },
    },
    "follow_through_height": {
        "low": {
            "easy": "공을 친 뒤 라켓을 반대쪽 어깨 위까지 끝까지 휘둘러 보세요.",
            "detail": "팔로스루가 낮아요 ({v}, 기준 {t} 이상). 라켓을 반대쪽 어깨 위까지 올리면 공에 회전이 더 걸려요.",
        },
        "high": {
            "easy": "팔로스루를 너무 높이 올리고 있어요. 어깨 높이 정도에서 마무리해 보세요.",
            "detail": "팔로스루가 너무 높아요 ({v}, 기준 {t} 이하). 어깨 높이 정도에서 마무리해 보세요.",
        },
    },
}

PRAISE = {
    "easy": "아주 좋아요! 지금 자세를 그대로 유지해 보세요.",
    "detail": "모든 지표가 목표 범위 안에 있어요. 지금 자세를 유지하면서 다음 단계에 도전해 보세요.",
}

# 지적할 것은 없지만 못 잰 지표가 있을 때 (PRAISE 대신)
UNMEASURED = "{names} 항목은 잘 보이지 않아 재지 못했어요. 전신이 나오게 다시 찍으면 더 정확해요."

# DTW 구간 비교 문장: (각도, 내 값이 큼/작음) → 상태
CURVE_STATE = {
    ("knee_angle", True): "무릎이 더 펴져 있어요",
    ("knee_angle", False): "무릎이 더 굽어 있어요",
    ("elbow_angle", True): "팔꿈치가 더 펴져 있어요",
    ("elbow_angle", False): "팔꿈치가 더 굽어 있어요",
    ("shoulder_rotation", True): "어깨가 더 많이 돌아가 있어요",
    ("shoulder_rotation", False): "어깨가 덜 돌아가 있어요",
}


@dataclass
class FeedbackItem:
    metric_code: str
    priority: int  # 1이 가장 중요
    message: str
    severity: float  # 정렬에 쓴 값 (벗어난 정도 × 중요도 × 가산)
    source: str = "rule"

    def to_dict(self) -> dict:
        return asdict(self)


def tone_of(user_level: str) -> str:
    return "easy" if user_level == "beginner" else "detail"


def metric_message(m: MetricScore, user_level: str) -> str:
    """지표 하나의 피드백 문장."""
    tone = tone_of(user_level)
    template = TEMPLATES[m.code][m.direction][tone]
    target = m.min if m.direction == "low" else m.max
    if m.code in ANGLE_METRICS:
        rounded = _round5(target, m.direction)
        if not m.min <= rounded <= m.max:  # 범위가 5°보다 좁으면 반올림한 값이 범위를 벗어날 수 있다
            rounded = target
        v, t = f"{m.value:.0f}", f"{rounded:.0f}"
        d = f"{abs(m.value - target):.0f}"
        extra = f" (목표 범위 {m.min:.0f}~{m.max:.0f}°)"
    else:
        v, t, d = f"{m.value:.2f}", f"{target:.2f}", f"{abs(m.value - target):.2f}"
        extra = f" (목표 범위 {m.min:.2f}~{m.max:.2f}, 몸통 길이 대비)"
    text = template.format(v=v, t=t, d=d, lo=m.min, hi=m.max)
    if user_level == "advanced":
        text += extra
    return text


def curve_message(diff: CurveDiff) -> str:
    phase = PHASE_NAMES_KO.get(diff.worst_phase, diff.worst_phase)
    state = CURVE_STATE.get((diff.angle, diff.worst_phase_diff > 0))
    if state is None:
        name = ANGLE_NAMES_KO.get(diff.angle, diff.angle)
        state = f"{name} 각도가 다르게 움직여요"
    return f"기준 스윙과 비교하면 {phase}에서 {state} (평균 {abs(diff.worst_phase_diff):.0f}° 차이)."


def make_feedback(
    score: ScoreResult,
    user_level: str = "beginner",
    curve_diffs: list[CurveDiff] | None = None,
) -> list[FeedbackItem]:
    """점수 결과로 피드백 문장 목록을 만든다 (중요한 순서)."""
    level = user_level if user_level in MAX_ITEMS else "advanced"
    boost = PRIORITY_BOOST[level]
    candidates = []
    for m in score.metrics:
        if m.direction not in ("low", "high") or m.deviation < BOOST_THRESHOLD:
            continue
        severity = m.deviation * m.weight * boost.get(m.code, 1.0)
        candidates.append((severity, m))
    candidates.sort(key=lambda c: -c[0])

    items = [
        FeedbackItem(m.code, i + 1, metric_message(m, level), round(sev, 3))
        for i, (sev, m) in enumerate(candidates[: MAX_ITEMS[level]])
    ]
    if level == "advanced" and curve_diffs:
        # 선수 자신의 스윙끼리도 나는 차이보다 클 때만 알려 준다
        top = max(curve_diffs, key=lambda d: abs(d.worst_phase_diff) - d.normal_diff)
        if abs(top.worst_phase_diff) - top.normal_diff >= DTW_MIN_DIFF:
            items.append(FeedbackItem(
                f"curve_{top.angle}", len(items) + 1, curve_message(top), abs(top.worst_phase_diff)
            ))
    if not items:
        missing = [m.name for m in score.metrics if m.direction == "missing"]
        message = UNMEASURED.format(names="·".join(missing)) if missing else PRAISE[tone_of(level)]
        items.append(FeedbackItem("all", 1, message, 0.0))
    return items


def _round5(x: float, direction: str) -> float:
    """목표 각도를 5° 단위로. 범위 안쪽으로 맞춘다 (너무 작으면 올림, 너무 크면 내림)."""
    return math.ceil(x / 5.0) * 5.0 if direction == "low" else math.floor(x / 5.0) * 5.0
