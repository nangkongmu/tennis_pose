"""프로 선수 영상 → 100점 기준과 모범 동작 (기획서 F4의 '프로 스윙 비교').

사용법 (저장소 폴더에서):
  python training/pro_reference.py --name 알카라스 --segment 영상1.mp4 45.9 49.7 --segment 영상2.mp4 4.27 6.33

- --segment: 영상 파일과, 스윙 하나가 들어 있는 구간(초). 여러 영상을 섞어도 된다. 측면에서 찍은 포핸드만 넣는다. 첫 구간이 모범 동작이 된다.
- 결과: models/standards_v3.json (수준 'pro' 하나), models/reference_v3.json
- 기준 범위 = 이 선수의 스윙들에서 나온 값 ± 여유(TOLERANCE). 범위 안이면 100점.
- 관절별 범위(joints)도 같은 방식으로 만든다. 선수 영상에서 안 보인 관절은 범위를 만들지 않는다.
- --bad-backswing: 백스윙 끝이 잘못 잡힌 구간의 번호(1부터). 눈으로 확인하고 적으면 그 구간의 백스윙 관절 값은 뺀다.
- 화면 녹화 영상은 같은 화면이 몇 프레임씩 멈춰 있어 손목 속도가 끊긴다. 멈춘 프레임은 빼고 계산한다.
- 영상은 저장하지 않는다. 관절 좌표와 각도만 남긴다.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from training.common import MODELS_DIR  # noqa: E402

from analysis.compare import compare_curves  # noqa: E402
from analysis.features import SwingData, swing_features  # noqa: E402
from analysis.joints import JOINT_NAMES  # noqa: E402
from analysis.pose_extractor import extract_landmarks  # noqa: E402
from analysis.scoring import CORE_METRICS, STANDARDS_VERSION  # noqa: E402

FROZEN_RATIO = 0.3  # 앞 프레임과의 차이가 보통(중앙값)의 이 비율보다 작으면 멈춘 프레임
NEAR_FRAMES = 7

# 선수 값에서 이만큼 벗어나도 100점 (스윙마다 조금씩 다르고 관절 인식에도 오차가 있어서 두는 여유).
# 데이터로 구한 값이 아니라 정한 값이다. 선수 스윙을 더 모으면 다시 정한다.
TOLERANCE: dict[str, float] = {
    "knee_angle_impact": 5.0,
    "elbow_angle_impact": 5.0,
    "shoulder_rotation_impact": 5.0,
    "contact_point": 0.1,
    "follow_through_height": 0.1,
}
JOINT_TOLERANCE = 5.0  # 관절별 각도의 여유(도). 위와 같이 정한 값이다
# 값이 가질 수 있는 한계 (각도는 0~180°)
LIMITS = {code: (0.0, 180.0) for code in TOLERANCE if "angle" in code or "rotation" in code}


def moving_frames(diffs: np.ndarray, ratio: float = FROZEN_RATIO) -> np.ndarray:
    """프레임마다 '앞 프레임과의 차이'(첫 프레임 제외)를 받아 남길 프레임(True)을 고른다."""
    diffs = np.asarray(diffs, float)
    if diffs.size == 0:
        return np.ones(1, dtype=bool)
    # 카메라가 움직이는 구간이 섞여도 되도록 전체가 아니라 앞뒤 몇 프레임의 중앙값과 비교한다
    padded = np.pad(diffs, NEAR_FRAMES, mode="reflect") if diffs.size > NEAR_FRAMES else None
    near = np.median(diffs) if padded is None else np.median(
        np.lib.stride_tricks.sliding_window_view(padded, 2 * NEAR_FRAMES + 1), axis=1
    )
    return np.concatenate([[True], diffs > ratio * near])


def cut_segment(video: Path, start: float, end: float, out: Path) -> int:
    """영상의 start~end 초를 잘라 멈춘 프레임을 빼고 저장한다. 남은 프레임 수를 돌려준다."""
    import cv2

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise FileNotFoundError(f"영상을 열 수 없습니다: {video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    first, last = int(round(start * fps)), int(round(end * fps))
    frames = []
    for i in range(last):
        if not cap.grab():
            break
        if i >= first:
            frames.append(cap.retrieve()[1])
    cap.release()
    if len(frames) < 3:
        raise ValueError(f"{start}~{end}초 구간에 프레임이 거의 없습니다")
    keep = moving_frames([cv2.absdiff(a, b).mean() for a, b in zip(frames, frames[1:])])
    h, w = frames[0].shape[:2]
    writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"MJPG"), fps, (w, h))
    writer.set(cv2.VIDEOWRITER_PROP_QUALITY, 97)
    for frame, ok in zip(frames, keep):
        if ok:
            writer.write(frame)
    writer.release()
    return int(keep.sum())


def pro_ranges(cores: list[dict[str, float]]) -> dict[str, dict]:
    """선수 스윙들의 값 → 지표별 100점 범위 (최소 - 여유 ~ 최대 + 여유)."""
    ranges = {}
    for code in CORE_METRICS:
        v = np.array([c[code] for c in cores], float)
        v = v[np.isfinite(v)]
        if not v.size:
            raise ValueError(f"'{CORE_METRICS[code]}' 값을 잴 수 없습니다. 다른 구간을 골라 주세요")
        ranges[code] = _range(v, TOLERANCE[code], LIMITS.get(code))
    return ranges


def _range(v: np.ndarray, tolerance: float, limits: tuple[float, float] | None) -> dict:
    lo, hi = float(v.min()) - tolerance, float(v.max()) + tolerance
    if limits:
        lo, hi = max(lo, limits[0]), min(hi, limits[1])
    return {
        "min": round(lo, 3),
        "max": round(hi, 3),
        "median": round(float(np.median(v)), 3),
        "count": int(v.size),
    }


def joint_ranges(joints: list[dict[str, float]], bad_backswing: tuple[int, ...] = ()) -> dict[str, dict]:
    """선수 스윙들의 관절 각도 → 관절·구간별 범위. bad_backswing: 백스윙 값을 뺄 스윙 번호(0부터)."""
    ranges = {}
    for name in JOINT_NAMES:
        skip = bad_backswing if name.endswith("_backswing") else ()
        v = np.array([j[name] for k, j in enumerate(joints) if k not in skip], float)
        v = v[np.isfinite(v)]
        if v.size:
            ranges[name] = _range(v, JOINT_TOLERANCE, (0.0, 180.0))
    return ranges


def build(
    swings: list[SwingData], name: str, version: str, bad_backswing: tuple[int, ...] = ()
) -> tuple[dict, dict]:
    """선수 스윙들 → (standards, reference) 파일 내용. 첫 스윙이 모범 동작."""
    note = f"{name} 측면 포핸드 {len(swings)}개로 만든 기준. 범위의 여유는 사람이 정한 값입니다."
    standards = {
        "version": version,
        "created": date.today().isoformat(),
        "stroke": "forehand",
        "provisional": False,
        "note": note,
        "sources": [name],
        "levels": {
            "pro": {
                "sample_count": len(swings),
                "people": 1,
                "metrics": pro_ranges([s.core for s in swings]),
                "joints": joint_ranges([s.joints for s in swings], bad_backswing),
            }
        },
        "weights": {code: 1.0 for code in CORE_METRICS},  # 한 사람 스윙으로는 중요도를 구할 수 없다
        "weights_source": "equal",
    }
    ref, p = swings[0], swings[0].phases
    span = max(p.follow_end - p.backswing_start, 1)
    reference = {
        "name": name,
        "title": f"{name} 포핸드",
        "level": "pro",
        "stroke": "forehand",
        "impact_pos": round((p.impact - p.backswing_start) / span, 3),
        "backswing_end_pos": round((p.backswing_end - p.backswing_start) / span, 3),
        "curves": {a: np.round(c, 2).tolist() for a, c in ref.curves.items()},
        "pose": np.round(ref.pose, 3).tolist(),
        "version": version,
        "provisional": False,
    }
    # 같은 선수의 다른 스윙이 모범 동작과 얼마나 다른지. 사용자 차이가 이보다 클 때만 피드백한다
    tolerance = {a: 0.0 for a in ref.curves}
    for s in swings[1:]:
        for d in compare_curves(s.curves, ref.curves, reference["impact_pos"], reference["backswing_end_pos"]):
            tolerance[d.angle] = max(tolerance[d.angle], abs(d.worst_phase_diff))
    reference["curve_tolerance"] = tolerance
    return standards, reference


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="프로 선수 영상으로 100점 기준 만들기")
    ap.add_argument("--name", required=True, help="선수 이름")
    ap.add_argument("--segment", nargs=3, action="append", required=True, metavar=("영상", "시작", "끝"))
    ap.add_argument("--hand", choices=["right", "left"], default="right")
    ap.add_argument("--bad-backswing", type=int, nargs="*", default=[], metavar="번호")
    ap.add_argument("--version", default=STANDARDS_VERSION)
    args = ap.parse_args(argv)

    swings = []
    with tempfile.TemporaryDirectory(prefix="tennis_pro_") as tmp:
        for k, (video, start, end) in enumerate(args.segment):
            clip = Path(tmp) / f"{k}.avi"
            n = cut_segment(Path(video), float(start), float(end), clip)
            s = swing_features(extract_landmarks(clip), args.hand)
            swings.append(s)
            print(f"{start}~{end}초 ({n}프레임) {s.phases}")
            for code, ko in CORE_METRICS.items():
                print(f"    {ko}: {s.core[code]:.2f}")

    bad = tuple(n - 1 for n in args.bad_backswing)
    for kind, data in zip(("standards", "reference"), build(swings, args.name, args.version, bad)):
        out = MODELS_DIR / f"{kind}_{args.version}.json"
        indent = 2 if kind == "standards" else None
        out.write_text(json.dumps(data, ensure_ascii=False, indent=indent), encoding="utf-8")
        print(f"결과: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
