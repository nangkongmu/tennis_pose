import numpy as np
import pytest

from analysis.compare import compare_curves, dtw, medoid_index, phase_of


def test_dtw_identical_is_zero():
    a = np.sin(np.linspace(0, 3, 30))
    d, path = dtw(a, a)
    assert d == pytest.approx(0)
    assert path[0] == (0, 0) and path[-1] == (29, 29)


def test_dtw_handles_time_shift_better_than_framewise():
    t = np.linspace(0, 1, 60)
    a = np.exp(-((t - 0.4) / 0.08) ** 2) * 50
    b = np.exp(-((t - 0.5) / 0.08) ** 2) * 50  # 같은 모양, 늦게 일어남
    d, _ = dtw(a, b)
    assert d < np.abs(a - b).sum() / 3


def test_dtw_window_limits_path():
    a = np.arange(20.0)
    _, path = dtw(a, a, window=2)
    assert all(abs(i - j) <= 3 for i, j in path)


def test_phase_of():
    assert phase_of(0, 60, 0.6, 0.3) == "backswing"
    assert phase_of(30, 60, 0.6, 0.3) == "forward"
    assert phase_of(59, 60, 0.6, 0.3) == "follow_through"


def test_compare_curves_finds_worst_phase_and_sign():
    ref = np.full(60, 150.0)
    user = ref.copy()
    user[45:] += 20  # 팔로스루 구간에서만 20° 큼
    diffs = compare_curves({"knee_angle": user}, {"knee_angle": ref}, impact_pos=0.6, backswing_end_pos=0.3)
    assert len(diffs) == 1
    assert diffs[0].worst_phase == "follow_through"
    assert diffs[0].worst_phase_diff > 10


def test_medoid_picks_middle_swing():
    base = np.linspace(0, 1, 60)
    curves = np.stack([np.stack([base * k] * 3) for k in (1.0, 2.0, 3.0)])
    assert medoid_index(curves) == 1
