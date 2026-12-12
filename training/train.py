"""4단계: 실력 추정 모델 학습·평가·SHAP (학습 3단계, LightGBM).

사용법:
  python training/train.py                 # models/skill_v1.pkl, models/report_v1.json
  python training/train.py --version v2

- 평가는 사람 단위로 나눈다 (GroupKFold). 같은 사람 스윙이 학습·평가에 섞이면 점수가 부풀려진다.
- SHAP 평균 중요도로 총점 가중치(weights)를 계산해 models/standards_{버전}.json 에 넣는다.
- 기획서: 모델은 실력별 30명 이상 모인 뒤에 믿을 만하다. 그 전에는 참고용.
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from training.common import FEATURES_PATH, MODELS_DIR  # noqa: E402
from training.standards import choose_rows  # noqa: E402

from analysis.features import FEATURE_NAMES  # noqa: E402
from analysis.scoring import CORE_METRICS, LEVEL_KO  # noqa: E402

MIN_WEIGHT = 0.3  # 중요도가 아주 작아도 지표가 총점에서 사라지지 않게


def make_model():
    from lightgbm import LGBMClassifier

    return LGBMClassifier(
        n_estimators=200,
        learning_rate=0.05,
        num_leaves=15,
        min_child_samples=5,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        random_state=0,
        verbose=-1,
    )


def cross_validate(x: pd.DataFrame, y: np.ndarray, groups: np.ndarray) -> dict:
    from sklearn.metrics import accuracy_score, confusion_matrix
    from sklearn.model_selection import GroupKFold

    classes = sorted(set(y))
    n_splits = min(5, len(set(groups)))
    pred = np.empty(len(y), dtype=object)
    folds = []
    for train_idx, test_idx in GroupKFold(n_splits=n_splits).split(x, y, groups):
        if len(set(y[train_idx])) < 2:
            continue
        model = make_model().fit(x.iloc[train_idx], y[train_idx])
        pred[test_idx] = model.predict(x.iloc[test_idx])
        folds.append(round(float(accuracy_score(y[test_idx], pred[test_idx])), 3))
    done = pred != None  # noqa: E711
    return {
        "n_splits": n_splits,
        "fold_accuracy": folds,
        "accuracy": round(float(accuracy_score(y[done], pred[done].astype(str))), 3),
        "classes": classes,
        "confusion_matrix": confusion_matrix(y[done], pred[done].astype(str), labels=classes).tolist(),
    }


def shap_importance(model, x: pd.DataFrame) -> dict[str, float]:
    """특징값별 SHAP 절댓값 평균 (클래스가 여러 개면 클래스 평균)."""
    import shap

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        values = shap.TreeExplainer(model).shap_values(x)
    arr = np.abs(np.asarray(values, dtype=float))
    # 모양이 (샘플, 특징) / (클래스, 샘플, 특징) / (샘플, 특징, 클래스) 중 하나
    if arr.ndim == 3:
        feat_axis = [i for i, s in enumerate(arr.shape) if s == x.shape[1]][-1]
        arr = np.moveaxis(arr, feat_axis, -1).reshape(-1, x.shape[1])
    mean = arr.mean(axis=0)
    return {n: float(v) for n, v in zip(x.columns, mean)}


def core_weights(importance: dict[str, float]) -> dict[str, float]:
    """핵심 지표 5개의 중요도를 평균 1이 되게 맞춘다 (최소 MIN_WEIGHT)."""
    raw = np.array([importance.get(c, 0.0) for c in CORE_METRICS])
    if raw.sum() <= 0:
        return {c: 1.0 for c in CORE_METRICS}
    w = np.maximum(raw / raw.mean(), MIN_WEIGHT)
    w = w / w.mean()
    return {c: round(float(v), 3) for c, v in zip(CORE_METRICS, w)}


def main(argv: list[str] | None = None) -> int:
    import joblib

    ap = argparse.ArgumentParser(description="실력 추정 모델 학습 (학습 4단계)")
    ap.add_argument("--version", default="v1")
    ap.add_argument("--include-thetis", action="store_true")
    args = ap.parse_args(argv)

    if not FEATURES_PATH.exists():
        print("data/features.csv 가 없습니다. 먼저 training/features.py 를 실행하세요.")
        return 1
    df, provisional = choose_rows(pd.read_csv(FEATURES_PATH), args.include_thetis)
    df = df.assign(skill=df["skill"].replace({"pro": "advanced"}))
    if df["skill"].nunique() < 2:
        print("실력 등급이 2개 이상 있어야 학습할 수 있습니다.")
        return 1
    x = df[FEATURE_NAMES].astype(float)
    y = df["skill"].to_numpy(dtype=str)
    groups = df["person"].to_numpy(dtype=str)

    cv = cross_validate(x, y, groups)
    model = make_model().fit(x, y)
    importance = shap_importance(model, x)
    weights = core_weights(importance)

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    bundle = {
        "model": model,
        "features": FEATURE_NAMES,
        "classes": list(model.classes_),
        "version": args.version,
        "provisional": provisional,
        "trained": date.today().isoformat(),
    }
    model_path = MODELS_DIR / f"skill_{args.version}.pkl"
    joblib.dump(bundle, model_path)

    report = {
        "version": args.version,
        "provisional": provisional,
        "samples": int(len(df)),
        "people": int(df["person"].nunique()),
        "per_level": df.groupby("skill")["person"].agg(["size", "nunique"]).rename(
            columns={"size": "swings", "nunique": "people"}).to_dict("index"),
        "cv": cv,
        "shap_importance": dict(sorted(importance.items(), key=lambda kv: -kv[1])),
        "core_weights": weights,
    }
    (MODELS_DIR / f"report_{args.version}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    std_path = MODELS_DIR / f"standards_{args.version}.json"
    if std_path.exists():
        std = json.loads(std_path.read_text(encoding="utf-8"))
        std["weights"], std["weights_source"] = weights, "shap"
        std_path.write_text(json.dumps(std, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"학습 데이터: 스윙 {report['samples']}개, {report['people']}명"
          + ("  (※ THETIS 임시 데이터)" if provisional else ""))
    print(f"사람 단위 {cv['n_splits']}겹 교차검증 정확도: {cv['accuracy']:.0%}  (겹별 {cv['fold_accuracy']})")
    print("  혼동행렬 (행=정답, 열=예측): " + ", ".join(LEVEL_KO.get(c, c) for c in cv["classes"]))
    for c, row in zip(cv["classes"], cv["confusion_matrix"]):
        print(f"    {LEVEL_KO.get(c, c):<4} {row}")
    print("중요한 특징값 (SHAP) 상위 5개:")
    for name, v in list(report["shap_importance"].items())[:5]:
        print(f"    {name:<26} {v:.3f}")
    print("총점 가중치: " + ", ".join(f"{CORE_METRICS[c]} {w}" for c, w in weights.items()))
    print(f"\n결과: {model_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
