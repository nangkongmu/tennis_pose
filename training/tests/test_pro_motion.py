"""보기 전용 모범 동작 만들기."""

import pytest

from analysis.pose_extractor import PoseSequence
from analysis.tests.conftest import standing_pose
from analysis.tests.test_swing_detector import make_swing
from training.pro_motion import motion_from_landmarks


@pytest.fixture
def raw():
    return PoseSequence(make_swing(standing_pose()), 30.0, 600, 600)


def test_motion_keeps_real_time_and_phases(raw):
    m = motion_from_landmarks(raw, 5, 11, 20, 35, "선수")
    assert (len(m["pose"]), len(m["pose"][0])) == (60, 33)
    assert m["duration_sec"] == 1.0
    assert (m["backswing_end_pos"], m["impact_pos"]) == (0.2, 0.5)
    assert all(len(c) == 60 for c in m["curves"].values())


def test_wrong_order_is_an_error(raw):
    with pytest.raises(ValueError, match="시간 순서"):
        motion_from_landmarks(raw, 5, 21, 20, 35, "선수")
