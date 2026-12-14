"""촬영 조건 검사 테스트 (합성 관절로)."""

import numpy as np

from analysis import landmarks as L
from analysis.setup_checker import check_pose, check_sequence, check_video_start, height_ratio, side_ratio

H = 1000.0  # 화면 높이(px)


def person(shoulder_gap: float = 10.0, top: float = 200.0, feet: float = 850.0, vis: float = 0.9) -> np.ndarray:
    """옆으로 선 사람 (어깨 간격 shoulder_gap px, 몸통 길이 250px)."""
    lm = np.zeros((33, 4))
    lm[:, 3] = vis
    lm[:, 0] = 300.0
    lm[[L.NOSE, L.LEFT_EYE, L.RIGHT_EYE], 1] = top
    lm[L.LEFT_SHOULDER, :2] = (300 - shoulder_gap / 2, 300)
    lm[L.RIGHT_SHOULDER, :2] = (300 + shoulder_gap / 2, 300)
    lm[[L.LEFT_HIP, L.RIGHT_HIP], 1] = 550
    lm[[L.LEFT_KNEE, L.RIGHT_KNEE], 1] = 700
    lm[[L.LEFT_ANKLE, L.RIGHT_ANKLE, L.LEFT_HEEL, L.RIGHT_HEEL, L.LEFT_FOOT_INDEX, L.RIGHT_FOOT_INDEX], 1] = feet
    return lm


def codes(result: dict) -> dict:
    return {c["code"]: c for c in result["checks"]}


def test_good_pose_passes():
    r = check_pose(person(), H)
    assert r["ok"] and r["person"]
    assert all(c["message"] == "" for c in r["checks"])


def test_side_ratio_formula():
    assert side_ratio(person(shoulder_gap=50)) == 50 / 250


def test_front_view_fails():
    c = codes(check_pose(person(shoulder_gap=100), H))  # 100/250 = 0.4 ≥ 0.3
    assert not c["side_view"]["ok"]
    assert c["side_view"]["message"] == "옆으로 서 주세요"


def test_ankle_hidden_fails_full_body():
    lm = person()
    lm[L.LEFT_ANKLE, 3] = 0.3
    c = codes(check_pose(lm, H))
    assert not c["full_body"]["ok"]
    assert "뒤로" in c["full_body"]["message"]


def test_distance_too_far_and_too_close():
    assert height_ratio(person(), H) == (850 - 200) * 1.06 / H
    far = codes(check_pose(person(top=500, feet=850), H))["distance"]
    assert not far["ok"] and "가까이" in far["message"]
    close = codes(check_pose(person(top=50, feet=990), H))["distance"]
    assert not close["ok"] and "멀리" in close["message"]


def test_no_person():
    r = check_pose(None, H)
    assert not r["ok"] and not r["person"]


def test_sequence_majority():
    seq = np.stack([person(), person(), person(shoulder_gap=120)])
    r = check_sequence(seq, H)
    assert r["ok"]
    seq = np.stack([person(shoulder_gap=120)] * 3 + [person()])
    assert not check_sequence(seq, H)["ok"]


def test_video_start_uses_first_second_only():
    # 30fps: 앞 1초(30프레임)는 정면, 그 뒤(스윙)는 측면 → 앞부분만 보므로 측면 경고
    seq = np.stack([person(shoulder_gap=120)] * 30 + [person()] * 60)
    r = check_video_start(seq, fps=30, image_height=H)
    assert r["frames"] == 30
    assert not r["ok"]
    assert r["warnings"] == ["옆으로 서 주세요"]


def test_video_start_ok_has_no_warnings():
    r = check_video_start(np.stack([person()] * 10), fps=30, image_height=H)
    assert r["ok"] and r["warnings"] == [] and r["frames"] == 10


def test_video_start_no_person():
    seq = np.full((5, 33, 4), np.nan)
    r = check_video_start(seq, fps=30, image_height=H)
    assert not r["ok"] and not r["person"] and r["warnings"]
