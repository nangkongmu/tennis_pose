import json

import numpy as np
import pytest

from analysis import landmarks as L
from analysis.coach import coach
from analysis.joints import JOINT_KO, JOINT_NAMES, PHASE_KO, compare_joints, joint_series, joint_values
from analysis.metrics import elbow_angle
from analysis.pose_extractor import PoseSequence
from analysis.swing_detector import SwingPhases
from analysis.tests.test_swing_detector import make_swing


def test_standing_pose_angles(pose):
    s = joint_series(pose[None])
    assert set(s) == set(JOINT_KO)
    assert s["front_knee"][0] == pytest.approx(180)
    assert s["back_hip"][0] == pytest.approx(180)
    assert s["off_elbow"][0] == pytest.approx(180)
    assert s["hit_shoulder"][0] == pytest.approx(0)  # 팔을 내린 상태
    assert s["trunk"][0] == pytest.approx(0)


def test_left_and_right_are_separate(pose):
    pose[L.LEFT_KNEE, :2] = [390, 400]  # 앞다리만 굽힘
    s = joint_series(pose[None])
    assert s["front_knee"][0] == pytest.approx(90, abs=1)
    assert s["back_knee"][0] == pytest.approx(180)


def test_hit_elbow_same_as_core_metric(pose):
    lm = make_swing(pose)
    np.testing.assert_allclose(joint_series(lm)["hit_elbow"], elbow_angle(lm))


def test_hidden_joint_is_nan(pose):
    pose[L.LEFT_WRIST, 3] = 0.3
    s = joint_series(pose[None])
    assert np.isnan(s["off_elbow"][0])
    assert np.isfinite(s["off_shoulder"][0])


def test_joint_values_names(pose):
    values = joint_values(make_swing(pose), SwingPhases(5, 19, 30, 40, 5.0))
    assert list(values) == JOINT_NAMES
    assert len(values) == 36  # 12곳 × 3구간


def test_compare_joints_status():
    r = {"front_knee_impact": {"min": 140.0, "max": 160.0}}

    def cell(value):
        joints = compare_joints({"front_knee_impact": value}, r)
        return next(j for j in joints if j["code"] == "front_knee")["phases"]["impact"]

    assert cell(150.0)["status"] == "ok"
    assert (cell(135.0)["status"], cell(135.0)["direction"]) == ("slight", "low")
    assert (cell(175.0)["status"], cell(175.0)["direction"]) == ("big", "high")
    assert cell(float("nan"))["value"] is None
    assert cell(float("nan"))["status"] == "unknown"


def test_coach_returns_joints_as_json(pose):
    lm = make_swing(pose)
    lm[:, L.LEFT_WRIST, 3] = 0.0
    result = coach(PoseSequence(lm, 30.0, 600, 600), level="beginner", hand="right")
    assert len(result["joints"]) == 12
    assert set(result["joints"][0]["phases"]) == set(PHASE_KO)
    json.dumps(result["joints"], allow_nan=False)  # DB(JSONB)에 NaN 을 넣을 수 없다
