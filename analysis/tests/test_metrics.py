import json
from pathlib import Path

import numpy as np
import pytest

from analysis import landmarks as L
from analysis.metrics import (
    after_impact,
    angle_3pt,
    arm_metrics,
    compute_metrics,
    contact_point,
    elbow_angle,
    follow_through_height,
    knee_angle,
    line_angle_diff,
    shoulder_rotation,
)
from analysis.swing_detector import SwingPhases, torso_length

CASES = json.loads((Path(__file__).parent / "angle_cases.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES)
def test_angle_matches_shared_cases(case):
    """app/src/utils/angle.ts 와 같은 값을 내야 하는 공통 케이스."""
    got = float(angle_3pt(case["a"], case["b"], case["c"]))
    if case["expected"] is None:
        assert np.isnan(got)
    else:
        assert got == pytest.approx(case["expected"], abs=1e-6)


def test_angle_vectorized_and_3d():
    a = np.array([[1, 0, 0], [0, 0, 1]])
    b = np.zeros((2, 3))
    c = np.array([[0, 1, 0], [0, 0, 2]])
    np.testing.assert_allclose(angle_3pt(a, b, c), [90.0, 0.0], atol=1e-9)


def test_line_angle_diff():
    assert line_angle_diff([0, 0], [1, 0], [0, 0], [1, 0]) == pytest.approx(0)
    assert line_angle_diff([0, 0], [1, 0], [0, 0], [0, 1]) == pytest.approx(90)
    assert line_angle_diff([0, 0], [1, 0], [0, 0], [-1, 0]) == pytest.approx(180)
    # -170° 와 170° 차이는 20°
    a = np.radians(170)
    b = np.radians(-170)
    assert line_angle_diff([0, 0], [np.cos(a), np.sin(a)], [0, 0], [np.cos(b), np.sin(b)]) == pytest.approx(20)


def test_straight_legs_and_arm(pose):
    seq = pose[None]
    assert knee_angle(seq)[0] == pytest.approx(180)
    assert elbow_angle(seq)[0] == pytest.approx(180)


def test_knee_uses_more_bent_leg(pose):
    pose[L.LEFT_KNEE, :2] = [390, 400]  # 왼무릎을 앞으로 → 굽힘
    seq = pose[None]
    left = angle_3pt(pose[L.LEFT_HIP, :2], pose[L.LEFT_KNEE, :2], pose[L.LEFT_ANKLE, :2])
    assert knee_angle(seq)[0] == pytest.approx(left)
    assert knee_angle(seq)[0] < 180


def test_elbow_right_angle(pose):
    pose[L.RIGHT_WRIST, :2] = [370, 260]  # 팔꿈치에서 앞으로 → 90°
    assert elbow_angle(pose[None])[0] == pytest.approx(90)


def test_shoulder_rotation_in_top_view(pose):
    # 엉덩이 선은 x축 방향(그대로), 어깨만 깊이(z) 방향으로 90° 돌림
    assert shoulder_rotation(pose[None])[0] == pytest.approx(0)
    pose[L.LEFT_SHOULDER, [0, 2]] = [300, -20]
    pose[L.RIGHT_SHOULDER, [0, 2]] = [300, 20]
    rot = shoulder_rotation(pose[None])[0]
    expected = line_angle_diff([300, -20], [300, 20], [290, -10], [310, 10])
    assert rot == pytest.approx(expected)
    assert rot == pytest.approx(45)


def _two_frames(pose, wrist_x0, wrist_x1):
    seq = np.stack([pose, pose])
    seq[0, L.RIGHT_WRIST, 0] = wrist_x0
    seq[1, L.RIGHT_WRIST, 0] = wrist_x1
    return seq


def test_contact_point_sign(pose):
    # 손목이 오른쪽(+x)으로 움직이며 왼발목(x=290)보다 40px 앞 → 몸통 100 대비 0.4
    seq = _two_frames(pose, 300, 330)
    assert contact_point(seq, fps=30, impact=1) == pytest.approx(0.4)
    # 반대 방향으로 치면 같은 위치라도 '뒤'
    seq = _two_frames(pose, 360, 330)
    assert contact_point(seq, fps=30, impact=1) == pytest.approx(-0.4)


def test_follow_through_height(pose):
    seq = np.stack([pose, pose, pose])
    seq[2, L.RIGHT_WRIST, 1] = 150  # 왼어깨(y=200)보다 50px 위
    assert follow_through_height(seq, impact=0, follow_end=2) == pytest.approx(0.5)
    assert follow_through_height(seq, impact=0, follow_end=1) < 0


def test_compute_metrics_shape(pose):
    seq = np.stack([pose] * 5)
    seq[:, L.RIGHT_WRIST, 0] += np.arange(5) * 10
    m = compute_metrics(seq, 30, SwingPhases(0, 1, 3, 4, 1.0))
    for key in ("knee_angle", "elbow_angle", "shoulder_rotation"):
        assert set(m[key]) == {"backswing", "impact", "follow_through"}
    assert m["knee_angle"]["impact"] == pytest.approx(180)
    assert isinstance(m["contact_point"], float)
    assert isinstance(m["follow_through_ok"], bool)


def test_after_impact_uses_middle_of_next_three_frames():
    series = np.array([160.0, 60.0, 90.0, 165.0, 158.0, 10.0])
    assert after_impact(series, 1) == 158.0
    assert after_impact(series, 5) == 10.0  # 뒤에 프레임이 없으면 임팩트 프레임
    assert after_impact(np.array([1.0, np.nan, 5.0, np.nan]), 0) == 5.0
    assert np.isnan(after_impact(np.full(4, np.nan), 0))


def test_arm_metrics_ignore_folded_arm_at_impact(pose):
    """보통 속도 영상처럼 임팩트 프레임 하나만 팔이 접혀 보여도, 편 팔로 잰다."""
    lm = np.stack([pose] * 8).astype(float)
    lm[:, L.RIGHT_SHOULDER, :2] = (300, 200)
    lm[:, L.RIGHT_ELBOW, :2] = (350, 200)
    lm[:, L.RIGHT_WRIST, :2] = (400, 200)
    lm[:, L.LEFT_ANKLE, 0] = 350
    lm[3, L.RIGHT_WRIST, :2] = (310, 210)
    lm[2, L.RIGHT_WRIST, :2] = (250, 200)
    m = arm_metrics(lm, lm, 30.0, 3)
    assert m["elbow_angle_impact"] == 180.0
    assert m["contact_point"] == pytest.approx(50 / torso_length(lm), abs=1e-3)
