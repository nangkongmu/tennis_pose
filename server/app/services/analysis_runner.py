"""영상 파일 1개 → 분석 결과 (analysis 패키지를 그대로 호출).

서버 쪽 일은 두 가지뿐이다.
1. analysis 패키지(학습과 같은 코드)로 관절 추출 → 점수 → 피드백 → 스켈레톤 영상.
2. 결과를 DB 표(analysis_metrics, feedbacks)에 맞는 모양으로 바꾸기.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

# analysis 패키지의 특징값 이름 → DB metric_code, phase (기획서 6장 analysis_metrics)
METRIC_MAP: dict[str, tuple[str, str]] = {
    "knee_angle_impact": ("knee_flexion", "impact"),
    "elbow_angle_impact": ("elbow_angle", "impact"),
    "shoulder_rotation_impact": ("shoulder_rotation", "impact"),
    "contact_point": ("contact_point", "impact"),
    "follow_through_height": ("follow_through", "follow_through"),
}

# 피드백과 함께 강조할 관절 (앱 스켈레톤에서 색칠)
HIGHLIGHT_JOINT: dict[str, str] = {
    "knee_flexion": "knee",
    "elbow_angle": "elbow",
    "shoulder_rotation": "shoulder",
    "contact_point": "wrist",
    "follow_through": "wrist",
    # 상급 피드백의 구간별 비교(DTW)
    "curve_knee_angle": "knee",
    "curve_elbow_angle": "elbow",
    "curve_shoulder_rotation": "shoulder",
}


@dataclass
class MetricRow:
    metric_code: str
    phase: str
    value: float | None
    reference_min: float
    reference_max: float
    score: int | None

    @property
    def reference_value(self) -> float:
        return round((self.reference_min + self.reference_max) / 2, 3)


@dataclass
class FeedbackRow:
    metric_code: str
    priority: int
    message: str
    highlight_joint: str | None
    source: str = "rule"


@dataclass
class RunResult:
    total_score: int | None
    impact_frame: int | None
    fps: float
    frames: int
    duration_sec: float
    target_level: str
    estimated_level: str | None
    standards_version: str
    model_version: str | None
    metrics: list[MetricRow] = field(default_factory=list)
    feedbacks: list[FeedbackRow] = field(default_factory=list)
    details: dict = field(default_factory=dict)


def to_rows(coach_result: dict) -> tuple[list[MetricRow], list[FeedbackRow]]:
    """analysis.coach.coach() 결과 → DB 행."""
    metrics = []
    for m in coach_result["score"]["metrics"]:
        code, phase = METRIC_MAP.get(m["code"], (m["code"][:30], "impact"))
        score = None if m["score"] is None else int(round(m["score"]))
        value = None if m["value"] is None else round(float(m["value"]), 3)
        metrics.append(MetricRow(code, phase, value, float(m["min"]), float(m["max"]), score))
    feedbacks = []
    for f in coach_result["feedback"]:
        code = METRIC_MAP.get(f["metric_code"], (f["metric_code"], ""))[0][:30]
        feedbacks.append(FeedbackRow(code, int(f["priority"]), f["message"], HIGHLIGHT_JOINT.get(code)))
    return metrics, feedbacks


def keypoints_json(raw) -> dict:
    """프레임별 관절 좌표 (픽셀, 소수 1자리). NaN 은 null."""
    import numpy as np

    lm = np.round(raw.landmarks.astype(float), 1)
    frames = [[[None if not np.isfinite(v) else float(v) for v in joint] for joint in frame] for frame in lm]
    return {"fps": raw.fps, "width": raw.width, "height": raw.height, "format": "x,y,z,visibility", "frames": frames}


def to_h264(path: Path) -> Path:
    """OpenCV 가 만든 mp4v 영상을 브라우저·폰에서 바로 재생되는 H.264 로 바꾼다 (ffmpeg 있을 때만)."""
    if shutil.which("ffmpeg") is None:
        return path
    out = path.with_name(path.stem + "_h264.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(path),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    if subprocess.run(cmd, check=False).returncode == 0 and out.exists():
        return out
    return path


def run_analysis(
    video_path: Path,
    work_dir: Path,
    skill_level: str | None = None,
    hand: str = "auto",
    render: bool = True,
) -> tuple[RunResult, Path, Path | None]:
    """영상 1개 분석. hand 는 사용자 프로필의 치는 손(right/left) 또는 auto. (결과, 관절 좌표 JSON 파일, 스켈레톤 영상 파일 또는 None)."""
    from analysis.coach import MODELS, coach
    from analysis.errors import AnalysisError
    from analysis.landmarks import LEFT_WRIST, RIGHT_WRIST
    from analysis.metrics import angle_series
    from analysis.pose_extractor import extract_landmarks, preprocess
    from analysis.renderer import render_video
    from analysis.setup_checker import check_video_start
    from analysis.skill_model import SKILL_VERSION
    from analysis.swing_detector import SwingPhases, choose_hitting_hand

    try:
        raw = extract_landmarks(video_path)
    except FileNotFoundError as e:
        raise AnalysisError("영상 파일을 열 수 없어요. 다른 영상으로 다시 해 주세요") from e
    if raw.num_frames < 3:
        raise AnalysisError("영상에서 프레임을 거의 읽지 못했어요")
    found = int((raw.landmarks[:, :, 3] > 0).any(axis=1).sum())
    if found < max(3, raw.num_frames // 4):
        raise AnalysisError("영상에서 사람을 거의 찾지 못했어요. 전신이 나오게 측면에서 찍어 주세요")

    # F2: 앞부분 1초로 촬영 조건 검사 (안 맞아도 분석은 하고, 결과 화면에 경고를 띄운다)
    setup = check_video_start(raw.landmarks, raw.fps, raw.height)

    if hand != "auto":
        hand = choose_hitting_hand(preprocess(raw).landmarks, raw.fps, hand)
    result = coach(raw, level=skill_level, hand=hand)
    metrics, feedbacks = to_rows(result)
    phases = SwingPhases(**result["phases"])

    work_dir.mkdir(parents=True, exist_ok=True)
    kp_path = work_dir / "keypoints.json"
    kp_path.write_text(json.dumps(keypoints_json(raw)), encoding="utf-8")

    video_out = None
    if render:
        plain = preprocess(raw)  # 원본 좌표 (그리기용)
        seq = preprocess(raw, left_handed=(result["hand"] == "left"))  # 계산용
        video_out = render_video(
            video_path,
            plain.landmarks,
            work_dir / "skeleton.mp4",
            phases=phases,
            series=angle_series(seq.landmarks),
            hitting_wrist=RIGHT_WRIST if result["hand"] == "right" else LEFT_WRIST,
        )
        video_out = to_h264(video_out)

    prediction = result.get("skill_prediction")
    has_model = (MODELS / f"skill_{SKILL_VERSION}.pkl").exists()
    total = result["score"]["total"]
    run = RunResult(
        total_score=None if total is None else int(round(total)),
        impact_frame=int(phases.impact),
        fps=float(raw.fps),
        frames=raw.num_frames,
        duration_sec=round(raw.num_frames / raw.fps, 2) if raw.fps else 0.0,
        target_level=result["score"]["target_level"],
        estimated_level=prediction["level"] if prediction else None,
        standards_version=result["standards_version"],
        model_version=SKILL_VERSION if has_model else None,
        metrics=metrics,
        feedbacks=feedbacks,
        details={
            "hand": result["hand"],
            "phases": result["phases"],
            "user_level": result["user_level"],
            "skill_prediction": prediction,
            "curve_diffs": result["curve_diffs"],
            "joints": result["joints"],
            "provisional": result["provisional"],
            "setup_check": setup,
        },
    )
    return run, kp_path, video_out
