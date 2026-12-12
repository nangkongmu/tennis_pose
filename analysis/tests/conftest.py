"""테스트용 가짜 자세 만들기."""

import numpy as np
import pytest

from analysis import landmarks as L


def standing_pose() -> np.ndarray:
    """측면에서 본 오른손잡이 선 자세 (33, 4), 픽셀 좌표, 신뢰도 1. 몸통 길이 = 100."""
    p = np.zeros((L.NUM_LANDMARKS, 4))
    p[:, 3] = 1.0
    p[:, :3] = [300, 100, 0]  # 얼굴 등 나머지는 머리 근처
    p[L.LEFT_SHOULDER, :3] = [290, 200, -10]
    p[L.RIGHT_SHOULDER, :3] = [310, 200, 10]
    p[L.LEFT_HIP, :3] = [290, 300, -10]
    p[L.RIGHT_HIP, :3] = [310, 300, 10]
    p[L.LEFT_ELBOW, :3] = [290, 260, 0]
    p[L.RIGHT_ELBOW, :3] = [310, 260, 0]
    p[L.LEFT_WRIST, :3] = [290, 320, 0]
    p[L.RIGHT_WRIST, :3] = [310, 320, 0]
    for side, x in ((("LEFT"), 290), (("RIGHT"), 310)):
        p[getattr(L, f"{side}_KNEE"), :3] = [x, 400, 0]
        p[getattr(L, f"{side}_ANKLE"), :3] = [x, 500, 0]
        p[getattr(L, f"{side}_HEEL"), :3] = [x - 5, 505, 0]
        p[getattr(L, f"{side}_FOOT_INDEX"), :3] = [x + 15, 505, 0]
    return p


@pytest.fixture
def pose() -> np.ndarray:
    return standing_pose()
