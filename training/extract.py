"""1단계: 영상 → 프레임별 관절 좌표 (+ 확인용 스켈레톤 영상).

사용법 (저장소 폴더에서):
  python training/extract.py                 # data/raw 영상 (없으면 THETIS로 임시 진행)
  python training/extract.py --thetis        # THETIS 영상도 포함
  python training/extract.py --limit 20      # 앞에서 20개만 (빠른 확인용)
  python training/extract.py --preview       # data/preview 에 스켈레톤 영상도 만들기 (느림)

결과:
  data/keypoints/{이름}.npz   관절 좌표. 이미 있으면 건너뛴다 (새 영상·바뀐 영상만 처리).
  data/manifest.csv           영상 목록과 라벨 (실력, 스트로크, 사람ID, 출처)
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import time

os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
from training.common import (  # noqa: E402
    KEYPOINT_DIR,
    MANIFEST_PATH,
    PREVIEW_DIR,
    ROOT,
    VideoItem,
    list_raw_videos,
    list_thetis_videos,
    load_excluded,
)

from analysis.pose_extractor import extract_landmarks, is_saved_pose_fresh  # noqa: E402


def select_videos(use_thetis: bool) -> list[VideoItem]:
    items = list_raw_videos()
    if not items and not use_thetis:
        print("data/raw 에 영상이 없어 THETIS(정면, 임시용)로 진행합니다.")
        use_thetis = True
    if use_thetis:
        items += list_thetis_videos()
    return items


def write_manifest(items: list[VideoItem]) -> None:
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    with MANIFEST_PATH.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["name", "video", "skill", "stroke", "person", "source", "keypoints"])
        for it in items:
            kp = KEYPOINT_DIR / f"{it.name}.npz"
            w.writerow([
                it.name,
                it.video.relative_to(ROOT).as_posix() if it.video.is_relative_to(ROOT) else it.video,
                it.skill, it.stroke, it.person, it.source,
                kp.relative_to(ROOT).as_posix(),
            ])


def render_preview(it: VideoItem) -> None:
    from analysis.cli import analyze_video

    analyze_video(it.video, PREVIEW_DIR, KEYPOINT_DIR, render=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="영상에서 관절 좌표 뽑기 (학습 1단계)")
    ap.add_argument("--thetis", action="store_true", help="data/thetis 영상도 포함")
    ap.add_argument("--limit", type=int, default=None, help="앞에서 몇 개만")
    ap.add_argument("--preview", action="store_true", help="스켈레톤 확인 영상도 만들기")
    args = ap.parse_args(argv)

    excluded = load_excluded()
    items = [it for it in select_videos(args.thetis) if it.name not in excluded]
    if args.limit:
        items = _spread(items, args.limit)
    if not items:
        print("처리할 영상이 없습니다. data/raw/{실력}/forehand/ 에 영상을 넣어 주세요.")
        return 1

    KEYPOINT_DIR.mkdir(parents=True, exist_ok=True)
    done = failed = skipped = 0
    ok_items = []
    start = time.time()
    for n, it in enumerate(items, 1):
        kp = KEYPOINT_DIR / f"{it.name}.npz"
        try:
            if is_saved_pose_fresh(it.video, kp):
                skipped += 1
            else:
                raw = extract_landmarks(it.video)
                raw.save(kp, it.video)
                done += 1
                print(f"[{n}/{len(items)}] {it.name}: {raw.num_frames}프레임 ({time.time() - start:.0f}초)")
            if args.preview:
                render_preview(it)
            ok_items.append(it)
        except Exception as e:  # 한 영상이 실패해도 계속
            failed += 1
            print(f"[{n}/{len(items)}] {it.name}: 실패 - {e}")

    write_manifest(ok_items)
    print(
        f"\n완료: 새로 추출 {done}개, 이미 있어서 건너뜀 {skipped}개, 실패 {failed}개."
        f"\n목록: {MANIFEST_PATH}"
    )
    return 0


def _spread(items: list[VideoItem], limit: int) -> list[VideoItem]:
    """--limit 일 때 실력별로 골고루 고른다 (한 실력만 뽑히지 않게)."""
    by_skill: dict[str, list[VideoItem]] = {}
    for it in items:
        by_skill.setdefault(it.skill, []).append(it)
    picked: list[VideoItem] = []
    while len(picked) < limit and any(by_skill.values()):
        for lst in by_skill.values():
            if lst and len(picked) < limit:
                picked.append(lst.pop(0))
    return picked


if __name__ == "__main__":
    sys.exit(main())
