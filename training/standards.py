"""3단계: 실력별 지표 기준 범위 (사분위 25%~75%) + 기준 스윙 (학습 1단계, 머신러닝 없음).

사용법:
  python training/standards.py                    # models/standards_v1.json, reference_v1.json
  python training/standards.py --version v2       # 새 버전으로 저장
  python training/standards.py --include-thetis   # 직접 찍은 영상이 있어도 THETIS를 섞기

규칙:
- data/raw 영상(측면)이 있으면 그것만 쓴다. 없으면 THETIS(정면)로 '임시 기준'을 만든다
  (provisional: true). 측면 영상이 모이면 다시 실행해서 바꾼다.
- 평균 대신 사분위를 쓰는 이유: 이상하게 친 몇 개 스윙에 기준이 흔들리지 않는다.
- 중요도(weights)는 처음엔 모두 1. training/train.py 가 SHAP 평균으로 채운다.
- 기준 스윙: 프로(없으면 상급) 스윙 중 다른 스윙들과 가장 비슷한 것 1개 (DTW 메도이드).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from training.common import CURVES_PATH, FEATURES_PATH, MODELS_DIR  # noqa: E402

from analysis.compare import medoid_index  # noqa: E402
from analysis.features import FEATURE_NAMES  # noqa: E402
from analysis.joints import JOINT_COLUMNS, JOINT_PREFIX  # noqa: E402
from analysis.scoring import CORE_COLUMNS, CORE_METRICS, CORE_PREFIX, LEVEL_KO  # noqa: E402

MEDOID_MAX = 80  # 기준 스윙 고를 때 비교할 최대 스윙 수 (시간 절약)
PROVISIONAL_NOTE = (
    "임시 기준: THETIS 공개 데이터(정면 촬영, 공 없이 친 스윙, 초급/상급만)로 만든 값입니다. "
    "측면 영상을 모으면 다시 만들어야 합니다."
)


def choose_rows(df: pd.DataFrame, include_thetis: bool) -> tuple[pd.DataFrame, bool]:
    """(사용할 행, 임시 기준 여부)."""
    has_raw = (df["source"] == "raw").any()
    if has_raw and not include_thetis:
        return df[df["source"] == "raw"], False
    return df, bool((df["source"] == "thetis").any())


def quartiles(values: pd.Series) -> dict | None:
    """사분위 범위. 값이 3개보다 적으면 None."""
    v = values.dropna()
    if len(v) < 3:
        return None
    q25, q50, q75 = np.percentile(v, [25, 50, 75])
    return {
        "min": round(float(q25), 3),
        "max": round(float(q75), 3),
        "median": round(float(q50), 3),
        "count": int(len(v)),
    }


def column_ranges(g: pd.DataFrame, columns: dict[str, str]) -> dict:
    """{결과 이름: 표의 열 이름} → 이름별 사분위 범위."""
    ranges = {name: quartiles(g[col]) for name, col in columns.items() if col in g}
    return {name: r for name, r in ranges.items() if r}


def level_ranges(df: pd.DataFrame) -> dict:
    # 핵심 지표는 채점할 때와 같은 방법으로 잰 값(core_ 열)으로 범위를 만든다.
    # 이름이 같은 특징값은 실력 모델용이라 팔꿈치·타점을 다르게 잰다 (analysis/features.py SwingData)
    metric_columns = {n: CORE_PREFIX + n if n in CORE_METRICS else n for n in FEATURE_NAMES}
    levels = {}
    for skill, g in df.groupby("skill"):
        levels[str(skill)] = {
            "sample_count": int(len(g)),
            "people": int(g["person"].nunique()),
            "metrics": column_ranges(g, metric_columns),
            "joints": column_ranges(g, {c.removeprefix(JOINT_PREFIX): c for c in JOINT_COLUMNS}),
        }
    order = list(LEVEL_KO)  # beginner, intermediate, advanced, pro 순서로
    return dict(sorted(levels.items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else 99))


def build_reference(df: pd.DataFrame, curves_path: Path) -> dict | None:
    if not curves_path.exists():
        return None
    data = np.load(curves_path)
    names = list(data["names"])
    index = {n: i for i, n in enumerate(names)}
    for level in ("pro", "advanced"):
        cand = df[(df["skill"] == level) & df["name"].isin(index)]
        if len(cand):
            break
    else:
        return None
    if len(cand) > MEDOID_MAX:
        cand = cand.sample(MEDOID_MAX, random_state=0)
    idx = [index[n] for n in cand["name"]]
    best = cand.iloc[medoid_index(data["curves"][idx])]
    i = index[best["name"]]
    span = max(int(best["follow_end"]) - int(best["backswing_start"]), 1)
    return {
        "name": str(best["name"]),
        "level": level,
        "stroke": str(best["stroke"]),
        "impact_pos": round((int(best["impact"]) - int(best["backswing_start"])) / span, 3),
        "backswing_end_pos": round((int(best["backswing_end"]) - int(best["backswing_start"])) / span, 3),
        "curves": {
            str(a): [round(float(x), 2) for x in data["curves"][i, k]]
            for k, a in enumerate(data["angles"])
        },
        # 골반 중심 원점·몸통 길이 1 기준 좌표 (60프레임 × 33관절 × x,y). 앱 2D 모범 동작 재생용
        "pose": np.round(data["poses"][i], 3).tolist(),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="실력별 기준 범위 만들기 (학습 3단계)")
    ap.add_argument("--version", default="v1")
    ap.add_argument("--include-thetis", action="store_true")
    args = ap.parse_args(argv)

    if not FEATURES_PATH.exists():
        print("data/features.csv 가 없습니다. 먼저 training/features.py 를 실행하세요.")
        return 1
    df_all = pd.read_csv(FEATURES_PATH)
    if not set(CORE_COLUMNS) <= set(df_all.columns):
        print("data/features.csv 가 예전 방식입니다. training/features.py 를 다시 실행하세요.")
        return 1
    df, provisional = choose_rows(df_all, args.include_thetis)

    standards = {
        "version": args.version,
        "created": date.today().isoformat(),
        "stroke": "forehand",
        "provisional": provisional,
        "note": PROVISIONAL_NOTE if provisional else "",
        "sources": sorted(df["source"].unique().tolist()),
        "levels": level_ranges(df),
        "weights": {code: 1.0 for code in CORE_METRICS},
        "weights_source": "equal",
    }
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    out = MODELS_DIR / f"standards_{args.version}.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    if old.get("weights_source") == "shap":  # train.py 가 넣은 중요도는 유지
        standards["weights"], standards["weights_source"] = old["weights"], "shap"
    out.write_text(json.dumps(standards, ensure_ascii=False, indent=2), encoding="utf-8")

    reference = build_reference(df, CURVES_PATH)
    if reference:
        reference.update(version=args.version, provisional=provisional)
        ref_out = MODELS_DIR / f"reference_{args.version}.json"
        ref_out.write_text(json.dumps(reference, ensure_ascii=False), encoding="utf-8")

    if provisional:
        print("※ " + PROVISIONAL_NOTE)
    print("\n핵심 지표 기준 범위 (25%~75%)")
    levels = standards["levels"]
    header = f"  {'지표':<14}" + "".join(f"{LEVEL_KO.get(lv, lv):>18}" for lv in levels)
    print(header)
    for code, ko in CORE_METRICS.items():
        cells = []
        for lv in levels.values():
            r = lv["metrics"].get(code)
            cells.append(f"{r['min']:>8.2f} ~ {r['max']:<7.2f}" if r else f"{'-':>18}")
        print(f"  {ko:<14}" + "".join(cells))
    for lv, info in levels.items():
        print(f"  {LEVEL_KO.get(lv, lv)}: 스윙 {info['sample_count']}개, {info['people']}명")
    print(f"\n결과: {out}")
    if reference:
        print(f"기준 스윙: {reference['name']} ({LEVEL_KO.get(reference['level'])}) → {ref_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
