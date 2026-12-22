"""프로 선수 영상 → 앱에서 보여 줄 모범 동작 (보기 전용, 채점에는 쓰지 않는다).

채점 기준(pro_reference.py)은 측면 영상만 쓸 수 있다. 뒤에서 찍으면 타점(앞뒤 거리)과 각도가
다르게 보여서, 섞으면 점수가 틀어진다. 대신 동작 자체는 '뒤에서 본 모습'으로 앱에 보여 준다.

사용법 (저장소 폴더에서). 시간은 영상에서 눈으로 확인한 초:
  python training/pro_motion.py 영상.mp4 --title "알카라스 포핸드 (뒤에서)" \
      --start 8.967 --backswing-end 9.367 --impact 9.633 --end 9.967

결과: models/reference_v3_back.json (채점용 reference_v3.json 옆에 두면 서버가 함께 보내 준다)
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from training.common import MODELS_DIR  # noqa: E402

from analysis.features import normalize_landmarks, resample  # noqa: E402
from analysis.metrics import angle_series  # noqa: E402
from analysis.pose_extractor import PoseSequence, extract_landmarks, preprocess  # noqa: E402

LEAD_IN = 0.5  # 관절 추적이 자리 잡도록 앞뒤로 더 읽는 시간(초)
SMOOTH = 3  # 보통 속도 영상은 팔이 몇 프레임 만에 지나가서, 채점용(5)보다 덜 다듬는다


def motion_from_landmarks(
    raw: PoseSequence, start: int, backswing_end: int, impact: int, end: int, title: str
) -> dict:
    """프레임 번호로 정한 스윙 구간 → 60프레임 모범 동작."""
    if not 0 <= start <= backswing_end < impact < end < raw.num_frames:
        raise ValueError("시간 순서가 '시작 ≤ 백스윙 끝 < 임팩트 < 끝' 이고 영상 안이어야 합니다")
    lm = preprocess(raw, smooth_window=SMOOTH).landmarks
    swing, span = slice(start, end + 1), end - start
    return {
        "title": title,
        "stroke": "forehand",
        "duration_sec": round(span / raw.fps, 3),  # 앱에서 1배속 = 실제 속도
        "impact_pos": round((impact - start) / span, 3),
        "backswing_end_pos": round((backswing_end - start) / span, 3),
        "curves": {a: np.round(resample(c[swing]), 2).tolist() for a, c in angle_series(lm).items()},
        "pose": np.round(resample(normalize_landmarks(lm)[swing]), 3).tolist(),
        "provisional": False,
    }


def cut(video: Path, first: int, last: int, out: Path) -> None:
    """first~last 프레임을 잘라 저장한다."""
    import cv2

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise FileNotFoundError(f"영상을 열 수 없습니다: {video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    size = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"MJPG"), fps, size)
    writer.set(cv2.VIDEOWRITER_PROP_QUALITY, 97)
    for i in range(last + 1):
        if not cap.grab():
            break
        if i >= first:
            writer.write(cap.retrieve()[1])
    writer.release()
    cap.release()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="프로 영상으로 보기 전용 모범 동작 만들기")
    ap.add_argument("video")
    ap.add_argument("--title", required=True)
    for name in ("start", "backswing-end", "impact", "end"):
        ap.add_argument(f"--{name}", type=float, required=True, help="초")
    ap.add_argument("--out", default=str(MODELS_DIR / "reference_v3_back.json"))
    args = ap.parse_args(argv)

    import cv2

    fps = cv2.VideoCapture(args.video).get(cv2.CAP_PROP_FPS) or 30.0
    marks = [int(round(t * fps)) for t in (args.start, args.backswing_end, args.impact, args.end)]
    lead = int(round(LEAD_IN * fps))
    with tempfile.TemporaryDirectory(prefix="tennis_motion_") as tmp:
        clip = Path(tmp) / "clip.avi"
        first = max(marks[0] - lead, 0)
        cut(Path(args.video), first, marks[3] + lead, clip)
        raw = extract_landmarks(clip)
    data = motion_from_landmarks(raw, *(m - first for m in marks), title=args.title)
    Path(args.out).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(f"결과: {args.out} ({data['duration_sec']}초 스윙)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
