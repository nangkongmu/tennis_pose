"""영상 분석 실행 스크립트.

사용법 (저장소 폴더에서):
  python -m analysis.cli data/thetis/forehand_flat/p1_foreflat_s1.avi
  python -m analysis.cli data/thetis/forehand_flat --limit 5      # 폴더 안 영상 5개
  python -m analysis.cli 내영상.mp4 --hand left                   # 왼손잡이

결과 (기본 data/preview/):
  {이름}_skeleton.mp4  스켈레톤 영상
  {이름}_impact.jpg    임팩트 순간 사진
  {이름}_metrics.json  구간·지표 값
그리고 data/keypoints/{이름}.npz 에 관절 좌표 원본을 저장한다.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

from analysis.landmarks import LEFT_WRIST, RIGHT_WRIST  # noqa: E402
from analysis.metrics import angle_series, compute_metrics  # noqa: E402
from analysis.pose_extractor import PoseSequence, extract_landmarks, preprocess  # noqa: E402
from analysis.renderer import render_video  # noqa: E402
from analysis.swing_detector import detect_hitting_hand, detect_swing  # noqa: E402

VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".m4v"}


def analyze_video(
    video: Path,
    out_dir: Path,
    keypoint_dir: Path,
    hand: str = "auto",
    render: bool = True,
) -> dict:
    """영상 1개 분석: 관절 추출 → 보정 → 스윙 구간 → 지표 → 스켈레톤 영상."""
    keypoint_path = keypoint_dir / f"{video.stem}.npz"
    if keypoint_path.exists():
        raw = PoseSequence.load(keypoint_path)  # 이미 뽑아 둔 좌표가 있으면 재사용
    else:
        raw = extract_landmarks(video)
        keypoint_dir.mkdir(parents=True, exist_ok=True)
        raw.save(keypoint_path)
    if raw.num_frames < 3:
        raise ValueError("프레임을 거의 읽지 못했습니다")

    plain = preprocess(raw)  # 원본 좌표계 (그리기용)
    if hand == "auto":
        hand = detect_hitting_hand(plain.landmarks, plain.fps)
    seq = preprocess(raw, left_handed=(hand == "left"))  # 오른손잡이 기준 좌표 (계산용)

    phases = detect_swing(seq.landmarks, seq.fps)
    metrics = compute_metrics(seq.landmarks, seq.fps, phases)
    result = {
        "video": str(video),
        "fps": round(seq.fps, 2),
        "frames": seq.num_frames,
        "hand": hand,
        "phases": {k: (round(v, 2) if isinstance(v, float) else v) for k, v in phases.to_dict().items()},
        "metrics": metrics,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{video.stem}_metrics.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if render:
        render_video(
            video,
            plain.landmarks,
            out_dir / f"{video.stem}_skeleton.mp4",
            phases=phases,
            series=angle_series(seq.landmarks),
            hitting_wrist=RIGHT_WRIST if hand == "right" else LEFT_WRIST,
            impact_image_path=out_dir / f"{video.stem}_impact.jpg",
        )
    return result


def print_summary(r: dict) -> None:
    p, m = r["phases"], r["metrics"]
    t = lambda f: f / r["fps"]  # noqa: E731
    print(f"\n=== {Path(r['video']).name}  ({r['frames']}프레임, {r['fps']}fps, 치는 손: {r['hand']})")
    print(
        f"  백스윙 {p['backswing_start']}~{p['backswing_end']}  →  임팩트 {p['impact']}"
        f" ({t(p['impact']):.2f}초)  →  팔로스루 끝 {p['follow_end']}"
    )
    print(f"  손목 최고 속도: {p['peak_speed']:.1f} 몸통길이/초")
    print("  각도(도)          백스윙   임팩트   팔로스루")
    for key, name in [
        ("knee_angle", "무릎 굽힘"),
        ("elbow_angle", "팔꿈치"),
        ("shoulder_rotation", "어깨 회전"),
    ]:
        v = m[key]
        print(f"  {name:<12} {_f(v['backswing'])} {_f(v['impact'])} {_f(v['follow_through'])}")
    print(f"  타점(앞발 대비): {m['contact_point']}  (양수 = 앞발보다 앞)")
    ok = "OK" if m["follow_through_ok"] else "부족"
    print(f"  팔로스루 높이: {m['follow_through_height']}  ({ok}, 0 이상이면 반대쪽 어깨 높이 도달)")


def _f(v: float | None) -> str:
    return f"{v:8.1f}" if v is not None else "       -"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="테니스 스윙 영상 분석 (관절·임팩트·각도·스켈레톤 영상)")
    ap.add_argument("path", help="영상 파일 또는 영상이 든 폴더")
    ap.add_argument("--hand", choices=["auto", "right", "left"], default="auto", help="치는 손 (기본: 자동)")
    ap.add_argument("--out", default="data/preview", help="결과 폴더 (기본 data/preview)")
    ap.add_argument("--keypoints", default="data/keypoints", help="관절 좌표 저장 폴더")
    ap.add_argument("--limit", type=int, default=None, help="폴더일 때 앞에서 몇 개만")
    ap.add_argument("--no-video", action="store_true", help="스켈레톤 영상 만들지 않기 (빠름)")
    args = ap.parse_args(argv)

    path = Path(args.path)
    if path.is_dir():
        videos = sorted(p for p in path.iterdir() if p.suffix.lower() in VIDEO_EXTS)[: args.limit]
    elif path.exists():
        videos = [path]
    else:
        print(f"파일이 없습니다: {path}")
        return 1

    failed = 0
    for video in videos:
        try:
            r = analyze_video(video, Path(args.out), Path(args.keypoints), args.hand, not args.no_video)
            print_summary(r)
        except Exception as e:  # 한 영상이 실패해도 나머지는 계속
            failed += 1
            print(f"\n=== {video.name}: 실패 - {e}")
    print(f"\n완료: {len(videos) - failed}/{len(videos)}개. 결과 폴더: {Path(args.out).resolve()}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
