"""프로 선수 스윙 → 100점 기준."""

import json

import numpy as np
import pytest

from analysis.coach import coach
from analysis.features import swing_features
from analysis.joints import JOINT_NAMES
from analysis.pose_extractor import PoseSequence
from analysis.scoring import CORE_METRICS, STANDARDS_VERSION, load_standards, score_swing
from analysis.tests.conftest import standing_pose
from analysis.tests.test_swing_detector import make_swing
from training.pro_reference import TOLERANCE, build, joint_ranges, moving_frames, pro_ranges

LEVELS = ("beginner", "intermediate", "advanced")


def test_frozen_frames_are_dropped():
    assert moving_frames([3.0, 3.2, 0.0, 0.1, 2.9]).tolist() == [True, True, True, False, False, True]
    assert moving_frames([]).tolist() == [True]


def test_frozen_frames_are_found_after_camera_pan():
    # 카메라가 빨리 움직인 뒤(차이가 큼) 천천히 움직이는 프레임을 멈춘 것으로 보면 안 된다
    diffs = [12.0] * 20 + [3.0] * 20
    assert moving_frames(diffs)[25:].all()
    diffs[30] = 0.1
    assert np.flatnonzero(~moving_frames(diffs)).tolist() == [31]


def test_ranges_cover_every_swing_with_tolerance():
    a = {c: 100.0 for c in CORE_METRICS} | {"contact_point": 0.1, "shoulder_rotation_impact": 4.0}
    b = {c: 110.0 for c in CORE_METRICS} | {"contact_point": 0.2, "shoulder_rotation_impact": 6.0}
    r = pro_ranges([a, b])
    assert (r["knee_angle_impact"]["min"], r["knee_angle_impact"]["max"]) == (95.0, 115.0)
    assert r["contact_point"]["max"] == pytest.approx(0.2 + TOLERANCE["contact_point"])
    assert r["shoulder_rotation_impact"]["min"] == 0.0  # 각도는 0보다 작을 수 없다


def test_missing_metric_is_an_error():
    with pytest.raises(ValueError, match="타점"):
        pro_ranges([{c: 100.0 for c in CORE_METRICS} | {"contact_point": np.nan}])


def test_joint_ranges_skip_bad_backswing_and_hidden_joints():
    a, b = {n: 100.0 for n in JOINT_NAMES}, {n: 120.0 for n in JOINT_NAMES}
    a["off_elbow_follow_through"] = b["off_elbow_follow_through"] = np.nan
    r = joint_ranges([a, b], bad_backswing=(1,))
    assert (r["hit_wrist_impact"]["min"], r["hit_wrist_impact"]["max"]) == (95.0, 125.0)
    assert (r["hit_wrist_backswing"]["max"], r["hit_wrist_backswing"]["count"]) == (105.0, 1)
    assert "off_elbow_follow_through" not in r


@pytest.mark.parametrize("level", LEVELS)
def test_pro_swing_itself_scores_100_at_every_level(tmp_path, level):
    raw = PoseSequence(make_swing(standing_pose()), 30.0, 600, 600)
    standards, reference = build([swing_features(raw, "right")], "선수", "v9")
    for kind, data in (("standards", standards), ("reference", reference)):
        (tmp_path / f"{kind}_v9.json").write_text(json.dumps(data), encoding="utf-8")
    result = coach(raw, level=level, hand="right", version="v9", models_dir=tmp_path)
    assert result["score"]["total"] == 100.0
    assert result["score"]["target_level"] == "pro"
    assert [f["metric_code"] for f in result["feedback"]] == ["all"]
    assert {c["status"] for j in result["joints"] for c in j["phases"].values()} == {"ok"}


@pytest.mark.parametrize("level", LEVELS)
def test_shipped_standards_use_alcaraz_as_100(level):
    standards = load_standards()
    assert standards["version"] == STANDARDS_VERSION and standards["sources"] == ["알카라스"]
    middle = {c: m["median"] for c, m in standards["levels"]["pro"]["metrics"].items()}
    assert len(standards["levels"]["pro"]["joints"]) >= 30  # 관절별 비교 기준도 들어 있다
    result = score_swing(middle, standards, level)
    assert (result.total, result.target_level, len(result.metrics)) == (100.0, "pro", 5)
