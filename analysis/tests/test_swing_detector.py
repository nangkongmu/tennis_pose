import numpy as np
import pytest

from analysis import landmarks as L
from analysis.swing_detector import (
    choose_hitting_hand,
    detect_hitting_hand,
    detect_swing,
    torso_length,
    wrist_speed,
)


def make_swing(pose, wrist=L.RIGHT_WRIST):
    """가짜 포핸드: 0~9 멈춤, 10~19 뒤로(테이크백), 20~22 잠깐 멈춤,
    23~30 앞으로 빠르게(30에서 최고), 31~35 감속, 36~ 멈춤."""
    x = [300.0] * 10
    x += [300 - 6 * (i + 1) for i in range(10)]          # 뒤로 60px
    x += [x[-1]] * 3                                     # 꼭짓점에서 멈춤
    steps = [5, 10, 15, 20, 25, 30, 35, 40]              # 점점 빨라짐 (마지막 프레임 = 임팩트)
    steps += [20, 10, 5, 2, 0.5]                         # 감속
    for s in steps:
        x.append(x[-1] + s)
    x += [x[-1]] * 6
    seq = np.stack([pose] * len(x)).astype(float)
    seq[:, wrist, 0] = x
    return seq


def test_torso_length(pose):
    assert torso_length(pose[None]) == pytest.approx(100)


def test_wrist_speed_units(pose):
    seq = np.stack([pose, pose])
    seq[1, L.RIGHT_WRIST, 0] += 10  # 10px/프레임, 30fps, 몸통 100px → 3 몸통/초
    assert wrist_speed(seq, fps=30)[1] == pytest.approx(3.0)


def test_detect_swing_phases(pose):
    seq = make_swing(pose)
    ph = detect_swing(seq, fps=30)
    assert ph.impact == 30
    assert ph.backswing_end == 19       # 마지막으로 뒤로 움직인 프레임
    assert ph.backswing_start == 10     # 테이크백 시작
    assert 32 <= ph.follow_end <= 35    # 거의 멈춘 지점
    assert ph.backswing_start < ph.backswing_end < ph.impact < ph.follow_end
    assert ph.peak_speed == pytest.approx(40 * 30 / 100)


def test_detect_swing_without_takeback(pose):
    seq = make_swing(pose)
    seq[10:23, L.RIGHT_WRIST, 0] = 240.0  # 테이크백 동작 없이 멈춰 있다가 바로 앞으로
    seq[:10, L.RIGHT_WRIST, 0] = 240.0
    ph = detect_swing(seq, fps=30)
    assert ph.impact == 30
    assert ph.backswing_end < ph.impact


def test_detect_hitting_hand(pose):
    assert detect_hitting_hand(make_swing(pose, L.RIGHT_WRIST), 30) == "right"
    assert detect_hitting_hand(make_swing(pose, L.LEFT_WRIST), 30) == "left"


def test_too_short(pose):
    with pytest.raises(ValueError):
        detect_swing(np.stack([pose, pose]), fps=30)


def test_choose_hitting_hand_trusts_profile_unless_clearly_wrong(pose):
    right = make_swing(pose, L.RIGHT_WRIST)
    assert choose_hitting_hand(right, 30, "right") == "right"
    assert choose_hitting_hand(right, 30, "left") == "right"  # 오른손만 움직임 → 반전된 영상

    # 왼손이 살짝 더 움직여도(1.2배) 프로필에 적힌 오른손을 믿는다
    both = right.copy()
    both[:, L.LEFT_WRIST, 0] = 290 + (right[:, L.RIGHT_WRIST, 0] - 300) * 1.2
    assert detect_hitting_hand(both, 30) == "left"
    assert choose_hitting_hand(both, 30, "right") == "right"
