import os

import numpy as np
import pytest

from analysis import landmarks as L
from analysis import pose_extractor
from analysis.pose_extractor import (
    PoseSequence,
    fill_low_confidence,
    is_saved_pose_fresh,
    load_or_extract,
    mirror_left_handed,
    preprocess,
    smooth,
)


def _seq(pose, n=6):
    return np.stack([pose] * n).astype(float)


def test_fill_interpolates_middle(pose):
    lm = _seq(pose)
    lm[:, L.RIGHT_WRIST, 0] = [0, 10, 999, 999, 40, 50]
    lm[2:4, L.RIGHT_WRIST, 3] = 0.2  # 신뢰도 낮음
    out = fill_low_confidence(lm)
    np.testing.assert_allclose(out[:, L.RIGHT_WRIST, 0], [0, 10, 20, 30, 40, 50])
    np.testing.assert_allclose(out[:, L.RIGHT_WRIST, 3], lm[:, L.RIGHT_WRIST, 3])  # 신뢰도는 그대로


def test_fill_edges_and_nan(pose):
    lm = _seq(pose)
    lm[:, L.NOSE, 0] = [np.nan, 5, 6, 7, 8, 999]
    lm[0, L.NOSE, 3] = 0.0
    lm[5, L.NOSE, 3] = 0.1
    out = fill_low_confidence(lm)
    np.testing.assert_allclose(out[:, L.NOSE, 0], [5, 5, 6, 7, 8, 8])


def test_fill_never_detected_stays_nan(pose):
    lm = _seq(pose)
    lm[:, L.LEFT_HEEL, 3] = 0.1
    out = fill_low_confidence(lm)
    assert np.isnan(out[:, L.LEFT_HEEL, :3]).all()
    assert np.isfinite(out[:, L.RIGHT_HEEL, :3]).all()


def test_smooth_keeps_constant_and_linear(pose):
    lm = _seq(pose, 10)
    lm[:, L.RIGHT_WRIST, 0] = np.arange(10) * 3.0
    out = smooth(lm, window=5)
    np.testing.assert_allclose(out[:, L.LEFT_HIP, :3], lm[:, L.LEFT_HIP, :3])
    np.testing.assert_allclose(out[2:-2, L.RIGHT_WRIST, 0], lm[2:-2, L.RIGHT_WRIST, 0])


def test_smooth_reduces_jitter(pose):
    lm = _seq(pose, 20)
    lm[:, L.RIGHT_WRIST, 1] += np.where(np.arange(20) % 2, 5.0, -5.0)
    out = smooth(lm, window=5)
    assert np.std(out[2:-2, L.RIGHT_WRIST, 1]) < np.std(lm[:, L.RIGHT_WRIST, 1]) / 3


def test_smooth_window_one_is_identity(pose):
    lm = _seq(pose)
    np.testing.assert_array_equal(smooth(lm, window=1), lm)


def test_mirror_swaps_sides(pose):
    lm = _seq(pose, 2)
    out = mirror_left_handed(lm, width=640)
    # 반전 후 '오른손목' = 원래 왼손목을 좌우로 뒤집은 것
    assert out[0, L.RIGHT_WRIST, 0] == pytest.approx(640 - pose[L.LEFT_WRIST, 0])
    assert out[0, L.LEFT_WRIST, 0] == pytest.approx(640 - pose[L.RIGHT_WRIST, 0])
    assert out[0, L.RIGHT_WRIST, 1] == pytest.approx(pose[L.LEFT_WRIST, 1])
    assert out[0, L.NOSE, 0] == pytest.approx(640 - pose[L.NOSE, 0])
    np.testing.assert_allclose(mirror_left_handed(out, 640), lm)  # 두 번 뒤집으면 원래대로


def test_preprocess_and_save_load(pose, tmp_path):
    seq = PoseSequence(_seq(pose), fps=30.0, width=640, height=480)
    out = preprocess(seq, left_handed=True)
    assert out.landmarks.shape == seq.landmarks.shape
    assert out.fps == 30.0
    path = tmp_path / "kp.npz"
    out.save(path)
    back = PoseSequence.load(path)
    np.testing.assert_allclose(back.landmarks, out.landmarks)
    assert (back.fps, back.width, back.height) == (30.0, 640, 480)


def test_replaced_video_with_same_name_is_extracted_again(tmp_path, monkeypatch):
    """같은 이름으로 다시 찍은 영상을 넣었을 때 예전 좌표를 쓰지 않는다."""
    video, saved = tmp_path / "me_01.mp4", tmp_path / "keypoints" / "me_01.npz"
    calls = []

    def fake_extract(path):
        calls.append(path)
        return PoseSequence(np.zeros((len(calls), 33, 4)), 30.0, 100, 100)

    monkeypatch.setattr(pose_extractor, "extract_landmarks", fake_extract)
    video.write_bytes(b"first")
    os.utime(video, (1000, 1000))
    assert load_or_extract(video, saved).num_frames == 1
    assert load_or_extract(video, saved).num_frames == 1  # 그대로면 다시 뽑지 않는다
    video.write_bytes(b"second take")
    os.utime(video, (1000, 1000))  # 옛날 시간 그대로 복사돼도 크기로 알아챈다
    assert load_or_extract(video, saved).num_frames == 2


def test_saved_pose_without_video_size_uses_time(tmp_path):
    video, saved = tmp_path / "a.mp4", tmp_path / "a.npz"
    video.write_bytes(b"x")
    PoseSequence(np.zeros((1, 33, 4)), 30.0, 100, 100).save(saved)
    os.utime(video, (1000, 1000))
    assert is_saved_pose_fresh(video, saved)
    later = saved.stat().st_mtime + 10
    os.utime(video, (later, later))
    assert not is_saved_pose_fresh(video, saved)
