"""스켈레톤 영상 만들기.

원본 영상 위에 관절과 뼈대를 그리고, 스윙 구간 이름과 각도를 글자로 표시한다.
(OpenCV 기본 글꼴은 한글이 안 나와서 화면 글자는 영어로 쓴다.)
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from analysis.landmarks import RIGHT_WRIST, SKELETON_EDGES
from analysis.swing_detector import SwingPhases

BONE_COLOR = (255, 255, 255)  # BGR
JOINT_COLOR = (0, 200, 255)
WRIST_COLOR = (0, 0, 255)
TEXT_COLOR = (255, 255, 255)
PHASE_COLORS = {
    "BACKSWING": (255, 160, 0),
    "FORWARD SWING": (0, 200, 0),
    "IMPACT": (0, 0, 255),
    "FOLLOW-THROUGH": (200, 0, 200),
}


def phase_label(frame: int, phases: SwingPhases | None) -> str | None:
    """프레임 번호가 어느 스윙 구간인지 (화면 표시용 영어 이름)."""
    if phases is None:
        return None
    if frame == phases.impact:
        return "IMPACT"
    if phases.backswing_start <= frame <= phases.backswing_end:
        return "BACKSWING"
    if phases.backswing_end < frame < phases.impact:
        return "FORWARD SWING"
    if phases.impact < frame <= phases.follow_end:
        return "FOLLOW-THROUGH"
    return None


def draw_scale(frame: np.ndarray) -> float:
    """화면 크기에 맞춘 그리기 배율. 짧은 변 480px = 1배 (작은 영상도 1배보다 줄이지 않는다)."""
    return max(1.0, min(frame.shape[:2]) / 480.0)


def draw_skeleton(
    frame: np.ndarray, joints: np.ndarray, hitting_wrist: int = RIGHT_WRIST
) -> np.ndarray:
    """프레임 한 장에 뼈대를 그린다. joints: (33, ≥2) 픽셀 좌표. NaN 관절은 건너뜀."""
    out = frame.copy()
    k = draw_scale(frame)
    pts = joints[:, :2]
    ok = np.all(np.isfinite(pts), axis=1)
    for a, b in SKELETON_EDGES:
        if ok[a] and ok[b]:
            cv2.line(out, _pt(pts[a]), _pt(pts[b]), BONE_COLOR, round(2 * k), cv2.LINE_AA)
    for j in range(11, len(pts)):  # 얼굴 관절(0~10)은 생략
        if ok[j]:
            cv2.circle(out, _pt(pts[j]), round(4 * k), JOINT_COLOR, -1, cv2.LINE_AA)
    if ok[hitting_wrist]:
        cv2.circle(out, _pt(pts[hitting_wrist]), round(8 * k), WRIST_COLOR, round(2 * k), cv2.LINE_AA)
    return out


def annotate(frame: np.ndarray, lines: list[str], label: str | None) -> np.ndarray:
    """왼쪽 위에 글자, 구간 이름이 있으면 테두리 색으로 표시."""
    out = frame
    k = draw_scale(frame)
    x = round(10 * k)
    for i, text in enumerate(lines):
        y = round((22 + i * 22) * k)
        cv2.putText(out, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6 * k, (0, 0, 0), round(3 * k), cv2.LINE_AA)
        cv2.putText(out, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6 * k, TEXT_COLOR, round(k), cv2.LINE_AA)
    if label:
        color = PHASE_COLORS.get(label, TEXT_COLOR)
        h, w = out.shape[:2]
        thick = round((8 if label == "IMPACT" else 4) * k)
        cv2.rectangle(out, (0, 0), (w - 1, h - 1), color, thick)
        cv2.putText(out, label, (x, h - round(15 * k)), cv2.FONT_HERSHEY_SIMPLEX, 0.9 * k, color, round(2 * k), cv2.LINE_AA)
    return out


def render_video(
    video_path: str | Path,
    landmarks: np.ndarray,
    out_path: str | Path,
    phases: SwingPhases | None = None,
    series: dict[str, np.ndarray] | None = None,
    hitting_wrist: int = RIGHT_WRIST,
    impact_image_path: str | Path | None = None,
) -> Path:
    """원본 영상 위에 스켈레톤을 그려 mp4로 저장한다.

    landmarks: 원본 영상 좌표계의 (프레임 수, 33, ≥2) 배열 (좌우 반전 전 좌표).
    series: 프레임별 각도 곡선 (metrics.angle_series 결과). 있으면 숫자를 표시.
    impact_image_path: 주면 임팩트 프레임을 사진으로도 저장.
    """
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise FileNotFoundError(f"영상을 열 수 없습니다: {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(out_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))

    i = 0
    while i < len(landmarks):
        ok, frame = cap.read()
        if not ok:
            break
        img = draw_skeleton(frame, landmarks[i], hitting_wrist)
        lines = [f"frame {i}"]
        if series:
            lines += [f"{_short(k)}: {_fmt(v[i])}" for k, v in series.items()]
        img = annotate(img, lines, phase_label(i, phases))
        writer.write(img)
        if impact_image_path and phases and i == phases.impact:
            Path(impact_image_path).parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(impact_image_path), img)
        i += 1
    cap.release()
    writer.release()
    return out_path


def _pt(p: np.ndarray) -> tuple[int, int]:
    return int(round(p[0])), int(round(p[1]))


def _fmt(v: float) -> str:
    return f"{v:.0f} deg" if np.isfinite(v) else "-"


def _short(name: str) -> str:
    return {"knee_angle": "knee", "elbow_angle": "elbow", "shoulder_rotation": "shoulder"}.get(
        name, name
    )
