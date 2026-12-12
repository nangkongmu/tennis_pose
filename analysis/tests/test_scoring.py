import pytest

from analysis.scoring import CORE_METRICS, next_level, pick_target_level, score_metric, score_swing


def standards(levels=("beginner", "advanced")):
    ranges = {
        "knee_angle_impact": {"min": 130, "max": 150},
        "elbow_angle_impact": {"min": 120, "max": 160},
        "shoulder_rotation_impact": {"min": 20, "max": 40},
        "contact_point": {"min": 0.1, "max": 0.4},
        "follow_through_height": {"min": 0.0, "max": 0.5},
    }
    return {
        "version": "v1",
        "provisional": True,
        "levels": {lv: {"metrics": ranges} for lv in levels},
        "weights": {c: 1.0 for c in CORE_METRICS},
    }


def test_score_inside_is_100():
    assert score_metric(140, 130, 150) == (100.0, 0.0, "ok")


def test_score_drops_linearly_to_zero_at_range_width():
    score, dev, direction = score_metric(160, 130, 150)  # 폭 20, 10 벗어남
    assert score == 50.0 and dev == pytest.approx(0.5) and direction == "high"
    assert score_metric(110, 130, 150)[0] == 0.0  # 폭만큼 벗어나면 0점
    assert score_metric(90, 130, 150)[0] == 0.0  # 더 벗어나도 0점
    assert score_metric(125, 130, 150)[2] == "low"


def test_score_missing():
    assert score_metric(None, 0, 1) == (None, 0.0, "missing")


def test_next_level():
    assert next_level("beginner") == "intermediate"
    assert next_level("intermediate") == "advanced"
    assert next_level("advanced") == "advanced"


def test_pick_target_falls_back_to_higher_level():
    # 임시 기준에는 중급이 없다 → 초급 사용자도 상급 기준과 비교
    assert pick_target_level("beginner", standards()) == "advanced"
    assert pick_target_level("beginner", standards(("beginner", "intermediate", "advanced"))) == "intermediate"
    assert pick_target_level("advanced", standards()) == "advanced"
    assert pick_target_level("advanced", standards(("beginner",))) == "beginner"


def test_score_swing_weighted_total():
    feats = {
        "knee_angle_impact": 160,  # 50점
        "elbow_angle_impact": 140,  # 100
        "shoulder_rotation_impact": 30,  # 100
        "contact_point": 0.2,  # 100
        "follow_through_height": 0.25,  # 100
    }
    std = standards()
    r = score_swing(feats, std, "beginner")
    assert r.target_level == "advanced"
    assert r.total == 90.0
    std["weights"]["knee_angle_impact"] = 3.0
    r = score_swing(feats, std, "beginner")
    assert r.total == pytest.approx((50 * 3 + 400) / 7, abs=0.1)
    knee = next(m for m in r.metrics if m.code == "knee_angle_impact")
    assert knee.direction == "high" and knee.name == "무릎 굽힘"
