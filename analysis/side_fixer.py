"""왼쪽·오른쪽이 뒤바뀐 관절 바로잡기 (보정 단계의 첫 순서).

옆에서 찍으면 두 팔·두 다리가 겹쳐서, MediaPipe 가 몇 프레임씩 왼쪽과 오른쪽을 바꿔 부르는 일이 있다.
상체와 다리가 따로 뒤바뀌기도 한다. 그러면 손목이 순간 이동한 것처럼 보이고, 앞발 대신 뒷발로 타점을 재게 된다.

몸은 한 프레임 사이에 조금만 움직이므로, 프레임마다 '그대로'와 '맞바꿈' 중 앞 프레임에서 덜 움직이는 쪽을 고른다.
한 프레임씩 고르면 한 번 틀린 뒤 계속 틀리므로, 영상 전체에서 움직임의 합이 가장 작은 조합을 찾는다 (Viterbi).
맞바꾼 프레임에는 작은 벌점을 줘서, 확실하지 않으면 MediaPipe 결과를 그대로 둔다.

한계: 뒤바뀐 채로 오래(약 0.3초 넘게) 이어지면 진짜와 구별하지 못해 그대로 둔다.
"""

from __future__ import annotations

import numpy as np

from analysis import landmarks as L

# 따로 뒤바뀔 수 있는 묶음(상체, 다리): (움직임을 재는 관절 쌍, 함께 맞바꾸는 관절 쌍)
# 골반은 몸통이라 어깨와 함께 바꾼다 (따로 바꾸면 어깨 회전이 180° 가까이 틀어진다)
UPPER_PAIRS = [
    (L.LEFT_SHOULDER, L.RIGHT_SHOULDER), (L.LEFT_ELBOW, L.RIGHT_ELBOW),
    (L.LEFT_WRIST, L.RIGHT_WRIST), (L.LEFT_HIP, L.RIGHT_HIP),
]
LEG_PAIRS = [(L.LEFT_KNEE, L.RIGHT_KNEE), (L.LEFT_ANKLE, L.RIGHT_ANKLE)]
GROUPS = [
    (UPPER_PAIRS, [p for p in L.LEFT_RIGHT_PAIRS if L.LEFT_SHOULDER <= p[0] <= L.LEFT_HIP]),
    (LEG_PAIRS, [p for p in L.LEFT_RIGHT_PAIRS if p[0] >= L.LEFT_KNEE]),
]
# 맞바꾼 상태로 1초 있을 때의 벌점 (몸통 길이 단위). 30fps 면 프레임당 0.8.
# 알카라스 영상 12개를 눈으로 확인하며 정했고, 프레임당 0.4~1.0 에서 결과가 거의 같았다
SWAP_PENALTY_PER_SEC = 24.0
# 두 프레임 전과의 움직임도 이 비중으로 더한다. 사이 프레임에서 관절이 뭉개져도 앞뒤를 이어 볼 수 있다
SKIP_WEIGHT = 0.5


def fix_swapped_sides(landmarks: np.ndarray, fps: float) -> np.ndarray:
    """상체 묶음과 다리 묶음에서 뒤바뀐 프레임을 찾아 좌우를 되돌린 새 배열을 돌려준다."""
    out = landmarks.astype(float, copy=True)
    for swapped, (_, pairs) in zip(find_swaps(landmarks, fps), GROUPS):
        for left, right in pairs:
            out[np.ix_(swapped, [left, right])] = out[np.ix_(swapped, [right, left])]
    return out


def find_swaps(landmarks: np.ndarray, fps: float) -> list[np.ndarray]:
    """묶음(상체, 다리)마다 프레임별로 뒤바뀌었는지(True)."""
    result = [np.zeros(landmarks.shape[0], dtype=bool) for _ in GROUPS]
    torso = landmarks[:, [L.LEFT_SHOULDER, L.RIGHT_SHOULDER, L.LEFT_HIP, L.RIGHT_HIP], :2].astype(float)
    used = [j for pairs, _ in GROUPS for pair in pairs for j in pair]
    seen = np.nonzero(np.isfinite(landmarks[:, used, :2]).all(axis=(1, 2)))[0]  # 사람이 잡힌 프레임
    if seen.size < 3:
        return result
    torso = torso[seen]
    size = float(np.median(np.linalg.norm(torso[:, :2].mean(axis=1) - torso[:, 2:].mean(axis=1), axis=1)))
    if size <= 0:
        return result
    # 카메라와 몸 전체의 움직임을 빼고, 몸통 길이 단위로 바꾼다
    xy = (landmarks[seen, :, :2] - torso.mean(axis=1, keepdims=True)) / size
    for swapped, (pairs, _) in zip(result, GROUPS):
        left, right = (xy[:, [p[side] for p in pairs]] for side in (0, 1))
        swapped[seen] = _smoothest(left, right, SWAP_PENALTY_PER_SEC / fps)
    return result


def _smoothest(left: np.ndarray, right: np.ndarray, penalty: float) -> np.ndarray:
    """움직임의 합 + 벌점이 가장 작은 '맞바꿈' 조합. left, right: (프레임 3개 이상, 관절, 2)."""

    def moves(gap: int) -> np.ndarray:
        """[t, a, b]: 프레임 t(상태 a) → t+gap(상태 b) 의 움직임. 상태 0 = 그대로, 1 = 맞바꿈."""

        def dist(p: np.ndarray, q: np.ndarray) -> np.ndarray:
            return np.linalg.norm(q[gap:] - p[:-gap], axis=-1).sum(axis=-1)

        same = dist(left, left) + dist(right, right)
        other = dist(left, right) + dist(right, left)
        return np.stack([same, other, other, same], axis=-1).reshape(-1, 2, 2)

    near, skip = moves(1), SKIP_WEIGHT * moves(2)
    state_cost = np.array([0.0, penalty])
    # cost[b, c]: 바로 앞 프레임이 b, 지금 프레임이 c 일 때까지의 가장 작은 합
    cost = near[0] + state_cost[:, None] + state_cost
    came_from = []
    for t in range(2, len(left)):
        total = cost[:, :, None] + skip[t - 2][:, None, :]  # [두 프레임 전 a, b, c]
        came_from.append(total.argmin(axis=0))
        cost = total.min(axis=0) + near[t - 1] + state_cost
    b, c = np.unravel_index(int(cost.argmin()), cost.shape)
    states = [c, b]
    for prev in reversed(came_from):
        b, c = prev[b, c], b
        states.append(b)
    return np.array(states[::-1], dtype=bool)
