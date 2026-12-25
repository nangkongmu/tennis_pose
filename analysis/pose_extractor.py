"""관절 추출과 보정 (분석 파이프라인 1~2단계).

- extract_landmarks: 영상에서 프레임마다 33개 관절 (x, y, z, 신뢰도)를 뽑는다.
- fix_swapped_sides (side_fixer.py): 왼쪽·오른쪽이 뒤바뀐 프레임을 되돌린다.
- fill_low_confidence: 신뢰도 0.5 미만 관절은 앞뒤 프레임으로 채운다.
- smooth: 이동 평균으로 떨림을 줄인다.
- mirror_left_handed: 왼손잡이는 좌우를 뒤집어 오른손잡이처럼 만든다.
- preprocess: 위 보정을 순서대로 한 번에 한다 (학습·서비스 공통).

좌표는 모두 **픽셀 단위**로 저장한다. MediaPipe는 0~1 비율로 주는데,
가로·세로 길이가 달라 그대로 각도를 재면 비틀어지기 때문이다.
z는 x와 같은 배율(영상 너비)을 곱한다.
"""

from __future__ import annotations

import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from analysis.landmarks import LEFT_RIGHT_PAIRS, NUM_LANDMARKS
from analysis.side_fixer import fix_swapped_sides

CONFIDENCE_THRESHOLD = 0.5

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_full/float16/latest/pose_landmarker_full.task"
)
DEFAULT_MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "pose_landmarker_full.task"


@dataclass
class PoseSequence:
    """영상 하나의 관절 좌표.

    landmarks: (프레임 수, 33, 4) 배열. 마지막 축은 x, y, z(픽셀), 신뢰도(0~1).
    사람이 안 잡힌 프레임은 x, y, z가 NaN, 신뢰도 0.
    """

    landmarks: np.ndarray
    fps: float
    width: int
    height: int

    @property
    def num_frames(self) -> int:
        return int(self.landmarks.shape[0])

    def save(self, path: str | Path, video: str | Path | None = None) -> None:
        """video 를 주면 그 파일 크기도 적어 둔다 (나중에 영상이 바뀌었는지 보려고)."""
        extra = {} if video is None else {"video_size": Path(video).stat().st_size}
        np.savez_compressed(
            path, landmarks=self.landmarks, fps=self.fps, width=self.width, height=self.height, **extra
        )

    @classmethod
    def load(cls, path: str | Path) -> "PoseSequence":
        d = np.load(path)
        return cls(d["landmarks"], float(d["fps"]), int(d["width"]), int(d["height"]))


def ensure_model(model_path: str | Path = DEFAULT_MODEL_PATH) -> Path:
    """MediaPipe 포즈 모델 파일이 없으면 내려받는다 (약 9MB, 처음 한 번만)."""
    model_path = Path(model_path)
    if not model_path.exists():
        model_path.parent.mkdir(parents=True, exist_ok=True)
        print(f"포즈 모델 내려받는 중: {model_path}")
        urllib.request.urlretrieve(MODEL_URL, model_path)
    return model_path


def extract_landmarks(
    video_path: str | Path,
    model_path: str | Path = DEFAULT_MODEL_PATH,
    max_frames: int | None = None,
) -> PoseSequence:
    """영상에서 프레임마다 33개 관절을 뽑는다 (MediaPipe Pose Landmarker, VIDEO 모드)."""
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    video_path = Path(video_path)
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise FileNotFoundError(f"영상을 열 수 없습니다: {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    options = vision.PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(ensure_model(model_path))),
        running_mode=vision.RunningMode.VIDEO,
        num_poses=1,
    )
    frames: list[np.ndarray] = []
    with vision.PoseLandmarker.create_from_options(options) as landmarker:
        i = 0
        while max_frames is None or i < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = landmarker.detect_for_video(image, int(round(i * 1000.0 / fps)))
            row = np.full((NUM_LANDMARKS, 4), np.nan)
            row[:, 3] = 0.0
            if result.pose_landmarks:
                for j, lm in enumerate(result.pose_landmarks[0]):
                    vis = lm.visibility if lm.visibility is not None else 1.0
                    row[j] = (lm.x * width, lm.y * height, lm.z * width, vis)
            frames.append(row)
            i += 1
    cap.release()

    landmarks = np.stack(frames) if frames else np.zeros((0, NUM_LANDMARKS, 4))
    return PoseSequence(landmarks, float(fps), width, height)


def is_saved_pose_fresh(video: str | Path, saved: str | Path) -> bool:
    """저장해 둔 좌표(saved)가 지금 이 영상의 것인가. 같은 이름으로 영상을 바꿔 넣었으면 False."""
    video, saved = Path(video), Path(saved)
    if not saved.exists() or video.stat().st_mtime > saved.stat().st_mtime:
        return False
    with np.load(saved) as d:  # 크기를 적기 전에 만든 파일은 시간만 본다
        return "video_size" not in d or int(d["video_size"]) == video.stat().st_size


def load_or_extract(video: str | Path, saved: str | Path) -> PoseSequence:
    """저장해 둔 좌표가 있으면 쓰고, 없거나 영상이 바뀌었으면 새로 뽑아 저장한다."""
    if is_saved_pose_fresh(video, saved):
        return PoseSequence.load(saved)
    raw = extract_landmarks(video)
    Path(saved).parent.mkdir(parents=True, exist_ok=True)
    raw.save(saved, video)
    return raw


def fill_low_confidence(
    landmarks: np.ndarray, threshold: float = CONFIDENCE_THRESHOLD
) -> np.ndarray:
    """신뢰도가 threshold 미만인 관절 좌표를 앞뒤 프레임으로 채운다.

    가운데 빈 곳은 선형 보간, 맨 앞·맨 뒤는 가장 가까운 정상 값으로 채운다.
    한 번도 제대로 잡히지 않은 관절은 NaN으로 남긴다. 신뢰도 값은 바꾸지 않는다.
    """
    out = landmarks.astype(float, copy=True)
    t = np.arange(out.shape[0])
    for j in range(out.shape[1]):
        good = (out[:, j, 3] >= threshold) & np.all(np.isfinite(out[:, j, :3]), axis=1)
        if good.all():
            continue
        if not good.any():
            out[:, j, :3] = np.nan
            continue
        for k in range(3):
            out[:, j, k] = np.interp(t, t[good], out[good, j, k])
    return out


def smooth(landmarks: np.ndarray, window: int = 5) -> np.ndarray:
    """가운데 기준 이동 평균으로 x, y, z 떨림을 줄인다. 양 끝은 끝 값을 늘려서 계산."""
    if window <= 1 or landmarks.shape[0] == 0:
        return landmarks.copy()
    if window % 2 == 0:
        window += 1
    half = window // 2
    out = landmarks.astype(float, copy=True)
    xyz = out[:, :, :3]
    padded = np.concatenate([np.repeat(xyz[:1], half, 0), xyz, np.repeat(xyz[-1:], half, 0)])
    csum = np.cumsum(np.concatenate([np.zeros_like(padded[:1]), padded]), axis=0)
    out[:, :, :3] = (csum[window:] - csum[:-window]) / window
    return out


def mirror_left_handed(landmarks: np.ndarray, width: float) -> np.ndarray:
    """좌우 반전: x를 뒤집고 왼쪽·오른쪽 관절 번호를 서로 바꾼다.

    z는 카메라와의 거리라서 그대로 둔다.
    """
    out = landmarks.astype(float, copy=True)
    out[:, :, 0] = width - out[:, :, 0]
    for left, right in LEFT_RIGHT_PAIRS:
        out[:, [left, right]] = out[:, [right, left]]
    return out


def preprocess(
    seq: PoseSequence,
    left_handed: bool = False,
    threshold: float = CONFIDENCE_THRESHOLD,
    smooth_window: int = 5,
) -> PoseSequence:
    """보정 단계 전체: 뒤바뀐 좌우 되돌리기 → 신뢰도 낮은 관절 채우기 → 이동 평균 → (왼손잡이면) 좌우 반전."""
    lm = fix_swapped_sides(seq.landmarks, seq.fps)
    lm = fill_low_confidence(lm, threshold)
    lm = smooth(lm, smooth_window)
    if left_handed:
        lm = mirror_left_handed(lm, seq.width)
    return PoseSequence(lm, seq.fps, seq.width, seq.height)
