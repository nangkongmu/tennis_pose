"""기준 스윙과 비교 (분석 파이프라인 6단계, DTW).

스윙마다 빠르기가 달라서 프레임 번호끼리 바로 비교하면 어긋난다.
DTW(동적 시간 워핑)는 두 곡선을 시간 축으로 늘이고 줄여 가장 잘 맞는 짝을 찾은 뒤 차이를 잰다.

fastdtw 대신 numpy로 직접 구현했다 (60프레임이라 충분히 빠르고, 윈도우에서 설치 문제도 없음).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

ANGLE_NAMES_KO = {
    "knee_angle": "무릎",
    "elbow_angle": "팔꿈치",
    "shoulder_rotation": "어깨 회전",
}
PHASE_NAMES_KO = {"backswing": "백스윙", "forward": "앞으로 휘두르는 구간", "follow_through": "팔로스루"}


def dtw(a: np.ndarray, b: np.ndarray, window: int | None = None) -> tuple[float, list[tuple[int, int]]]:
    """두 곡선 a(n,) 또는 (n, d), b(m,) 또는 (m, d)의 DTW 거리와 맞춘 짝 목록.

    거리 = 짝지은 점들의 차이(유클리드) 합. window 를 주면 |i - j*n/m| <= window 안에서만 찾는다.
    NaN 은 0 차이로 본다.
    """
    a = np.asarray(a, float).reshape(len(a), -1)
    b = np.asarray(b, float).reshape(len(b), -1)
    n, m = len(a), len(b)
    if n == 0 or m == 0:
        raise ValueError("빈 곡선은 비교할 수 없습니다")
    cost = np.nan_to_num(np.linalg.norm(a[:, None, :] - b[None, :, :], axis=2))
    acc = np.full((n + 1, m + 1), np.inf)
    acc[0, 0] = 0.0
    for i in range(1, n + 1):
        if window is None:
            lo, hi = 1, m
        else:
            center = i * m / n
            lo, hi = max(1, int(center - window)), min(m, int(np.ceil(center + window)))
        for j in range(lo, hi + 1):
            acc[i, j] = cost[i - 1, j - 1] + min(acc[i - 1, j], acc[i, j - 1], acc[i - 1, j - 1])
    # 거꾸로 따라가며 짝 찾기
    path = []
    i, j = n, m
    while i > 0 and j > 0:
        path.append((i - 1, j - 1))
        step = np.argmin([acc[i - 1, j - 1], acc[i - 1, j], acc[i, j - 1]])
        if step == 0:
            i, j = i - 1, j - 1
        elif step == 1:
            i -= 1
        else:
            j -= 1
    path.reverse()
    return float(acc[n, m]), path


@dataclass
class CurveDiff:
    angle: str
    mean_diff: float  # DTW로 맞춘 뒤 평균 각도 차이 (도, 부호 = 내 값 - 기준)
    mean_abs_diff: float
    worst_phase: str  # 차이가 가장 큰 구간
    worst_phase_diff: float  # 그 구간 평균 차이 (부호 포함)
    normal_diff: float = 0.0  # 선수 자신의 스윙끼리도 이만큼은 차이 난다 (기준 파일의 curve_tolerance)

    def to_dict(self) -> dict:
        return asdict(self)


def phase_of(index: int, length: int, impact_pos: float, backswing_end_pos: float) -> str:
    """60프레임 곡선 안의 위치가 어느 구간인지. *_pos 는 0~1 비율."""
    t = index / max(length - 1, 1)
    if t <= backswing_end_pos:
        return "backswing"
    if t <= impact_pos:
        return "forward"
    return "follow_through"


def compare_curves(
    user: dict[str, np.ndarray],
    reference: dict[str, np.ndarray],
    impact_pos: float,
    backswing_end_pos: float,
    window: int | None = 10,
    tolerance: dict[str, float] | None = None,
) -> list[CurveDiff]:
    """내 각도 곡선과 기준 곡선을 DTW로 맞추고, 각도마다 차이가 큰 구간을 찾는다.

    impact_pos, backswing_end_pos: 기준 스윙에서 임팩트·백스윙 끝의 위치 (0~1).
    tolerance: 각도별 normal_diff. 결과는 평균 차이가 큰 순서.
    """
    diffs = []
    for name, ref in reference.items():
        if name not in user:
            continue
        u = np.asarray(user[name], float)
        r = np.asarray(ref, float)
        _, path = dtw(u, r, window)
        d = np.array([u[i] - r[j] for i, j in path])
        phases = np.array([phase_of(j, len(r), impact_pos, backswing_end_pos) for _, j in path])
        ok = np.isfinite(d)
        if not ok.any():
            continue
        by_phase = {
            p: float(np.mean(d[(phases == p) & ok])) for p in PHASE_NAMES_KO if ((phases == p) & ok).any()
        }
        worst = max(by_phase, key=lambda p: abs(by_phase[p]))
        diffs.append(CurveDiff(
            angle=name,
            mean_diff=round(float(np.mean(d[ok])), 1),
            mean_abs_diff=round(float(np.mean(np.abs(d[ok]))), 1),
            worst_phase=worst,
            worst_phase_diff=round(by_phase[worst], 1),
            normal_diff=(tolerance or {}).get(name, 0.0),
        ))
    diffs.sort(key=lambda x: -x.mean_abs_diff)
    return diffs


def medoid_index(curves: np.ndarray, window: int | None = 10) -> int:
    """여러 스윙 곡선 (개수, 각도 수, 프레임) 중 다른 스윙들과 DTW 거리 합이 가장 작은 것.

    평균 곡선은 실제로 존재하지 않는 동작이 될 수 있어, 실제 스윙 하나를 기준으로 고른다.
    """
    k = len(curves)
    if k == 0:
        raise ValueError("스윙이 없습니다")
    # 각도마다 크기가 비슷하도록 표준편차로 나눠서 비교
    scale = np.nanstd(curves, axis=(0, 2), keepdims=True)
    scale[~np.isfinite(scale) | (scale == 0)] = 1.0
    z = np.transpose(curves / scale, (0, 2, 1))  # (개수, 프레임, 각도)
    total = np.zeros(k)
    for i in range(k):
        for j in range(i + 1, k):
            d, _ = dtw(z[i], z[j], window)
            total[i] += d
            total[j] += d
    return int(np.argmin(total))
