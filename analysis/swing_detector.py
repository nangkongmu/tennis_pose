"""스윙 구간 찾기 (분석 파이프라인 3단계).

- 임팩트: 치는 손 손목 속도가 가장 빠른 프레임.
- 백스윙 끝(테이크백 꼭짓점): 임팩트 전에 손목이 마지막으로 '뒤로' 움직인 프레임.
  손목 가로 방향이 임팩트 때와 반대인 구간이 테이크백이다.
- 백스윙 시작: 백스윙 끝에서 거슬러 올라가며 손목이 거의 멈춘(속도≈0) 지점.
- 팔로스루 끝: 임팩트 뒤 손목 속도가 다시 거의 0이 되는 지점.

속도 단위는 '몸통 길이/초'라서 사람 키나 카메라 거리와 상관없이 비교할 수 있다.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from analysis.errors import AnalysisError
from analysis.landmarks import (
    LEFT_HIP,
    LEFT_SHOULDER,
    LEFT_WRIST,
    RIGHT_HIP,
    RIGHT_SHOULDER,
    RIGHT_WRIST,
)

# 최고 속도의 이 비율보다 느리면 '거의 멈춤'으로 본다
STILL_RATIO = 0.15
# 손목 최고 속도(몸통 길이/초)가 이보다 느리면 스윙이 아닌 것으로 본다.
# THETIS 포핸드 20개는 3.3~7.9, 가만히 서 있으면 0.3 이하였다.
MIN_SWING_SPEED = 1.5
# 프로필의 치는 손과 반대쪽 손목이 이 배수 이상 빠르면 반대쪽을 치는 손으로 본다 (좌우 반전된 영상 등)
OPPOSITE_HAND_RATIO = 1.5


@dataclass
class SwingPhases:
    """스윙 구간 프레임 번호."""

    backswing_start: int
    backswing_end: int
    impact: int
    follow_end: int
    peak_speed: float  # 임팩트 때 손목 속도 (몸통 길이/초)

    def to_dict(self) -> dict:
        return asdict(self)


def torso_length(landmarks: np.ndarray) -> float:
    """어깨 중심 ~ 골반 중심 거리의 중앙값 (픽셀). 몸 크기 기준으로 쓴다."""
    shoulder = (landmarks[:, LEFT_SHOULDER, :2] + landmarks[:, RIGHT_SHOULDER, :2]) / 2
    hip = (landmarks[:, LEFT_HIP, :2] + landmarks[:, RIGHT_HIP, :2]) / 2
    length = float(np.nanmedian(np.linalg.norm(shoulder - hip, axis=1)))
    if not np.isfinite(length) or length <= 0:
        raise AnalysisError("몸통 길이를 잴 수 없습니다 (어깨·골반이 잡히지 않음)")
    return length


def wrist_velocity(landmarks: np.ndarray, fps: float, wrist: int = RIGHT_WRIST) -> np.ndarray:
    """손목 속도 벡터 (프레임 수, 2), 단위 몸통 길이/초. 첫 프레임은 두 번째 값으로 채운다."""
    pos = landmarks[:, wrist, :2]
    vel = np.zeros_like(pos)
    if len(pos) > 1:
        vel[1:] = np.diff(pos, axis=0) * fps / torso_length(landmarks)
        vel[0] = vel[1]
    return np.nan_to_num(vel)


def wrist_speed(landmarks: np.ndarray, fps: float, wrist: int = RIGHT_WRIST) -> np.ndarray:
    """손목 속력 (프레임 수,), 단위 몸통 길이/초."""
    return np.linalg.norm(wrist_velocity(landmarks, fps, wrist), axis=1)


def detect_hitting_hand(landmarks: np.ndarray, fps: float) -> str:
    """두 손목 중 더 많이 움직인 쪽(평균 속력이 큰 쪽)을 치는 손으로 본다.

    최고 속도 하나만 보면 관절이 순간 튀는 프레임에 속을 수 있어 평균을 쓴다.
    반환값: 'right' 또는 'left'.
    """
    right = float(np.mean(wrist_speed(landmarks, fps, RIGHT_WRIST)))
    left = float(np.mean(wrist_speed(landmarks, fps, LEFT_WRIST)))
    return "right" if right >= left else "left"


def choose_hitting_hand(landmarks: np.ndarray, fps: float, preferred: str) -> str:
    """사용자가 고른 손(preferred)을 쓰되, 반대쪽 손목이 훨씬 빠를 때만 반대쪽을 고른다.

    속도만으로 고르면(detect_hitting_hand) 두 손이 비슷하게 움직이는 스윙에서 틀리기 쉽다.
    평균과 최고 속력이 모두 크게 앞설 때만 바꿔서, 관절이 잠깐 튄 것에 속지 않게 한다.
    """
    other = "left" if preferred == "right" else "right"
    wrists = {"right": RIGHT_WRIST, "left": LEFT_WRIST}
    mine = wrist_speed(landmarks, fps, wrists[preferred])
    theirs = wrist_speed(landmarks, fps, wrists[other])
    if all(stat(theirs) > OPPOSITE_HAND_RATIO * stat(mine) for stat in (np.mean, np.max)):
        return other
    return preferred


def detect_swing(
    landmarks: np.ndarray,
    fps: float,
    wrist: int = RIGHT_WRIST,
    still_ratio: float = STILL_RATIO,
) -> SwingPhases:
    """손목 속도로 백스윙 시작·백스윙 끝·임팩트·팔로스루 끝 프레임을 찾는다.

    왼손잡이는 미리 좌우 반전(preprocess)해서 오른쪽 손목으로 넘기는 것이 기본이다.
    """
    n = landmarks.shape[0]
    if n < 3:
        raise ValueError("프레임이 너무 적습니다")
    vel = wrist_velocity(landmarks, fps, wrist)
    speed = np.linalg.norm(vel, axis=1)

    impact = int(np.argmax(speed))
    peak = float(speed[impact])
    still = still_ratio * peak

    # 팔로스루 끝: 임팩트 뒤 처음으로 거의 멈춘 프레임
    after = np.nonzero(speed[impact + 1 :] < still)[0]
    follow_end = impact + 1 + int(after[0]) if after.size else n - 1

    # 임팩트 때 가로 진행 방향. 반대로 움직이는 프레임 = 테이크백
    direction = np.sign(vel[impact, 0]) or 1.0
    moving_back = (vel[:, 0] * direction < 0) & (speed >= still)
    back_frames = np.nonzero(moving_back[:impact])[0]

    if back_frames.size:
        backswing_end = int(back_frames[-1])
        start = backswing_end
        while start > 0 and speed[start - 1] >= still:
            start -= 1
        backswing_start = start
    else:
        # 테이크백을 못 찾으면: 임팩트 전 가장 느린 프레임을 꼭짓점으로
        backswing_end = int(np.argmin(speed[: impact + 1]))
        before = np.nonzero(speed[:backswing_end] < still)[0]
        backswing_start = int(before[-1]) if before.size else 0

    return SwingPhases(backswing_start, backswing_end, impact, follow_end, peak)
