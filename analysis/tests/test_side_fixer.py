import numpy as np
import pytest

from analysis import landmarks as L
from analysis.pose_extractor import PoseSequence, preprocess
from analysis.side_fixer import GROUPS, find_swaps, fix_swapped_sides

FPS = 30.0
UPPER, LEGS = (pairs for _, pairs in GROUPS)


def swing_video(pose: np.ndarray, frames: int = 40) -> np.ndarray:
    """두 발을 벌리고 서서 오른손을 뒤에서 앞으로 휘두르는 가짜 영상. 카메라도 조금씩 움직인다."""
    lm = np.repeat(pose[None], frames, axis=0)
    t = np.linspace(0, 1, frames)
    lm[:, L.LEFT_KNEE, 0], lm[:, L.LEFT_ANKLE, 0] = 330, 350
    lm[:, L.RIGHT_KNEE, 0], lm[:, L.RIGHT_ANKLE, 0] = 270, 250
    lm[:, L.LEFT_ELBOW, 0], lm[:, L.LEFT_WRIST, 0] = 330, 350
    lm[:, L.RIGHT_ELBOW, 0] = 240 + 110 * t
    lm[:, L.RIGHT_WRIST, 0] = 180 + 260 * t
    lm[:, L.RIGHT_WRIST, 1] = 280 - 90 * t
    lm[:, :, 0] += (40 * t)[:, None]
    return lm


def swap(lm: np.ndarray, pairs: list[tuple[int, int]], frames: list[int]) -> np.ndarray:
    out = lm.copy()
    for left, right in pairs:
        out[np.ix_(frames, [left, right])] = out[np.ix_(frames, [right, left])]
    return out


def test_clean_video_is_unchanged(pose):
    lm = swing_video(pose)
    assert np.array_equal(fix_swapped_sides(lm, FPS), lm)


@pytest.mark.parametrize("frames", [[10], [18, 20], [25, 26, 27], [0], [39]])
@pytest.mark.parametrize("groups", [[UPPER], [LEGS], [UPPER, LEGS]])
def test_swapped_frames_are_restored(pose, frames, groups):
    lm = swing_video(pose)
    broken = lm
    for pairs in groups:
        broken = swap(broken, pairs, frames)
    assert not np.array_equal(broken, lm)
    assert np.array_equal(fix_swapped_sides(broken, FPS), lm)


def test_upper_and_legs_are_found_separately(pose):
    upper, legs = find_swaps(swap(swing_video(pose), LEGS, [12, 13]), FPS)
    assert not upper.any()
    assert np.nonzero(legs)[0].tolist() == [12, 13]


def test_missing_frames_and_short_videos(pose):
    lm = swing_video(pose)
    lm[5:8, :, :3] = np.nan
    lm[5:8, :, 3] = 0
    fixed = fix_swapped_sides(swap(lm, UPPER, [15]), FPS)
    assert np.array_equal(fixed, lm, equal_nan=True)
    assert np.array_equal(fix_swapped_sides(lm[:2], FPS), lm[:2])
    nobody = np.full((10, L.NUM_LANDMARKS, 4), np.nan)
    assert np.isnan(fix_swapped_sides(nobody, FPS)).all()


def test_preprocess_uses_it(pose):
    lm = swing_video(pose)
    good = preprocess(PoseSequence(lm, FPS, 640, 640)).landmarks
    broken = swap(lm, UPPER + LEGS, [20])
    assert np.allclose(preprocess(PoseSequence(broken, FPS, 640, 640)).landmarks, good)
