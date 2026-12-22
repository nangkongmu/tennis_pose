"""영상 전체 분석(coach)에서 '스윙이 아닌 영상'을 걸러내는지."""

import numpy as np
import pytest

from analysis import landmarks as L
from analysis.coach import coach
from analysis.errors import AnalysisError
from analysis.pose_extractor import PoseSequence
from analysis.tests.test_swing_detector import make_swing


def seq(landmarks):
    return PoseSequence(landmarks, 30.0, 600, 600)


def test_standing_still_is_not_scored(pose):
    lm = np.stack([pose] * 90)
    lm[:, :, :2] += np.random.default_rng(0).normal(0, 1, lm[:, :, :2].shape)  # 관절 떨림
    with pytest.raises(AnalysisError, match="스윙을 찾지 못했어요"):
        coach(seq(lm), level="beginner")


def test_hidden_wrists_are_not_scored(pose):
    lm = make_swing(pose)
    lm[:, [L.LEFT_WRIST, L.RIGHT_WRIST], 3] = 0.0  # 손목이 한 번도 안 보임
    with pytest.raises(AnalysisError, match="스윙을 찾지 못했어요"):
        coach(seq(lm), level="beginner")


def test_real_swing_is_scored(pose):
    assert coach(seq(make_swing(pose)), level="beginner")["score"]["total"] is not None
