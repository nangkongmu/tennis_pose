"""2단계: 관절 좌표 → 정규화 → 스윙 구간 → 특징값 약 30개.

사용법:  python training/features.py

계산은 analysis/features.py 를 그대로 쓴다 (서비스와 같은 코드).
결과:
  data/features.csv   영상 1개 = 1줄 (라벨 + 특징값)
  data/curves.npz     60프레임 각도 곡선·정규화 관절 좌표 (기준 스윙 만들 때 사용)
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from training.common import (  # noqa: E402
    CURVES_PATH,
    FEATURES_PATH,
    MANIFEST_PATH,
    ROOT,
    load_excluded,
)

from analysis.features import ANGLES, FEATURE_NAMES, swing_features  # noqa: E402
from analysis.joints import JOINT_COLUMNS, JOINT_PREFIX  # noqa: E402
from analysis.pose_extractor import PoseSequence  # noqa: E402
from analysis.scoring import CORE_COLUMNS, CORE_PREFIX  # noqa: E402

LABEL_COLUMNS = ["name", "skill", "stroke", "person", "source", "hand",
                 "backswing_start", "backswing_end", "impact", "follow_end"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="특징값 계산 (학습 2단계)")
    ap.parse_args(argv)

    if not MANIFEST_PATH.exists():
        print("data/manifest.csv 가 없습니다. 먼저 training/extract.py 를 실행하세요.")
        return 1
    manifest = list(csv.DictReader(MANIFEST_PATH.open(encoding="utf-8")))
    excluded = load_excluded()

    rows, curves, poses, names = [], [], [], []
    failed = 0
    for item in manifest:
        if item["name"] in excluded:
            continue
        try:
            raw = PoseSequence.load(ROOT / item["keypoints"])
            swing = swing_features(raw)
        except Exception as e:
            failed += 1
            print(f"{item['name']}: 건너뜀 - {e}")
            continue
        p = swing.phases
        rows.append({
            "name": item["name"], "skill": item["skill"], "stroke": item["stroke"],
            "person": item["person"], "source": item["source"], "hand": swing.hand,
            "backswing_start": p.backswing_start, "backswing_end": p.backswing_end,
            "impact": p.impact, "follow_end": p.follow_end,
            **{k: round(v, 4) if np.isfinite(v) else np.nan for k, v in swing.features.items()},
            **{CORE_PREFIX + k: v for k, v in swing.core.items()},
            **{JOINT_PREFIX + k: v for k, v in swing.joints.items()},
        })
        curves.append(np.stack([swing.curves[a] for a in ANGLES]))
        poses.append(swing.pose)
        names.append(item["name"])

    if not rows:
        print("특징값을 만든 영상이 없습니다.")
        return 1
    df = pd.DataFrame(rows, columns=LABEL_COLUMNS + FEATURE_NAMES + CORE_COLUMNS + JOINT_COLUMNS)
    df.to_csv(FEATURES_PATH, index=False, encoding="utf-8")
    np.savez_compressed(
        CURVES_PATH,
        names=np.array(names),
        angles=np.array(ANGLES),
        curves=np.stack(curves).astype(np.float32),  # (영상 수, 3, 60)
        poses=np.stack(poses).astype(np.float32),  # (영상 수, 60, 33, 2)
    )
    print(f"완료: {len(rows)}개 영상, 특징값 {len(FEATURE_NAMES)}개 (실패 {failed}개)")
    print(df.groupby("skill").size().rename("영상 수").to_string())
    print(f"결과: {FEATURES_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
