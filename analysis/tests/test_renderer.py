import cv2
import numpy as np

from analysis import landmarks as L
from analysis.renderer import draw_skeleton, phase_label, render_video
from analysis.swing_detector import SwingPhases


def test_phase_label():
    ph = SwingPhases(2, 5, 8, 11, 1.0)
    assert phase_label(0, ph) is None
    assert phase_label(3, ph) == "BACKSWING"
    assert phase_label(6, ph) == "FORWARD SWING"
    assert phase_label(8, ph) == "IMPACT"
    assert phase_label(10, ph) == "FOLLOW-THROUGH"
    assert phase_label(12, ph) is None
    assert phase_label(3, None) is None


def test_draw_skeleton_draws_and_skips_nan(pose):
    frame = np.zeros((600, 640, 3), np.uint8)
    pose[L.LEFT_HEEL, :2] = np.nan
    out = draw_skeleton(frame, pose)
    assert out.sum() > 0
    assert frame.sum() == 0  # 원본은 그대로


def test_render_video(pose, tmp_path):
    src = tmp_path / "in.avi"
    w = cv2.VideoWriter(str(src), cv2.VideoWriter_fourcc(*"MJPG"), 10, (640, 600))
    for _ in range(6):
        w.write(np.full((600, 640, 3), 40, np.uint8))
    w.release()
    lm = np.stack([pose] * 6)
    out = render_video(
        src, lm, tmp_path / "out.mp4", SwingPhases(0, 1, 3, 4, 1.0),
        series={"elbow_angle": np.full(6, 170.0)}, impact_image_path=tmp_path / "impact.jpg",
    )
    cap = cv2.VideoCapture(str(out))
    assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) == 6
    cap.release()
    assert (tmp_path / "impact.jpg").exists()
