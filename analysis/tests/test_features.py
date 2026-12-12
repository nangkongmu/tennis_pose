import numpy as np
import pytest

from analysis import landmarks as L
from analysis.features import (
    FEATURE_NAMES,
    SWING_FRAMES,
    normalize_landmarks,
    resample,
    swing_features,
    swing_features_from_landmarks,
    trunk_lean,
)
from analysis.pose_extractor import PoseSequence
from analysis.tests.test_swing_detector import make_swing


def test_resample_length_and_ends():
    out = resample(np.array([0.0, 10.0, 20.0]), 5)
    assert out.shape == (5,)
    assert out[0] == 0 and out[-1] == 20
    assert out[2] == pytest.approx(10)


def test_resample_fills_nan():
    out = resample(np.array([0.0, np.nan, 20.0]), 3)
    assert np.allclose(out, [0, 10, 20])


def test_normalize_pelvis_origin_and_torso_unit(pose):
    norm = normalize_landmarks(pose[None])
    pelvis = (norm[0, L.LEFT_HIP] + norm[0, L.RIGHT_HIP]) / 2
    assert np.allclose(pelvis, 0)
    # 어깨 중심은 골반 위로 몸통 길이 1 (화면 y는 아래로 커짐)
    shoulder = (norm[0, L.LEFT_SHOULDER] + norm[0, L.RIGHT_SHOULDER]) / 2
    assert shoulder[1] == pytest.approx(-1.0)


def test_trunk_lean_upright_is_zero(pose):
    assert trunk_lean(pose[None])[0] == pytest.approx(0.0)


def test_swing_features_has_all_names(pose):
    seq = make_swing(pose)
    data = swing_features_from_landmarks(seq, fps=30)
    assert list(data.features) == FEATURE_NAMES
    assert 25 <= len(FEATURE_NAMES) <= 35  # 기획서: 약 30개
    assert data.phases.impact == 30
    assert data.features["forward_swing_time"] == pytest.approx((30 - 19) / 30)
    assert data.features["stance_width_impact"] == pytest.approx(0.2)
    for curve in data.curves.values():
        assert curve.shape == (SWING_FRAMES,)
    assert data.pose.shape == (SWING_FRAMES, 33, 2)


def test_swing_features_from_raw_detects_mirrored_hand(pose):
    # 왼손으로 친 영상 → 좌우 반전 후 오른손 기준으로 같은 값이 나와야 한다
    seq = make_swing(pose, wrist=L.LEFT_WRIST)
    raw = PoseSequence(seq, 30.0, 600, 600)
    data = swing_features(raw)
    assert data.hand == "left"
    assert data.phases.impact > data.phases.backswing_end


def test_every_feature_has_korean_name():
    from analysis.features import FEATURE_KO

    assert set(FEATURE_KO) == set(FEATURE_NAMES)
