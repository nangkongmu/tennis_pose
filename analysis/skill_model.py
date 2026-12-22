"""실력 추정 모델 불러오기·예측 (기획서 7-2 3단계, 7-3).

모델은 training/train.py 가 models/skill_v1.pkl 로 만든다 (LightGBM).
'왜 이 등급인지'는 LightGBM 의 기여도(pred_contrib, SHAP 값과 같은 방식)로 계산해서
서비스에서는 shap 패키지 없이도 동작한다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

SKILL_VERSION = "v1"  # 채점 기준 버전(scoring.STANDARDS_VERSION)과 따로 관리한다
DEFAULT_MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / f"skill_{SKILL_VERSION}.pkl"
LEVEL_ORDER = ("beginner", "intermediate", "advanced")


@dataclass
class SkillPrediction:
    level: str
    probabilities: dict[str, float]
    # 한 단계 위로 판정받지 못한 이유가 된 특징값 (기여도가 가장 마이너스인 순서)
    holding_back: list[str] = field(default_factory=list)


def load_skill_model(path: str | Path = DEFAULT_MODEL_PATH) -> dict | None:
    """모델 묶음(dict)을 읽는다. 파일이 없으면 None."""
    import joblib

    path = Path(path)
    return joblib.load(path) if path.exists() else None


def predict_skill(bundle: dict, features: dict[str, float], top: int = 3) -> SkillPrediction:
    model = bundle["model"]
    names: list[str] = bundle["features"]
    classes: list[str] = list(bundle["classes"])
    x = pd.DataFrame([[features.get(n, np.nan) for n in names]], columns=names, dtype=float)
    proba = model.predict_proba(x)[0]
    level = classes[int(np.argmax(proba))]
    probs = {c: round(float(p), 3) for c, p in zip(classes, proba)}

    # 예측한 등급보다 한 단계 위 등급의 점수를 깎은 특징값 찾기
    higher = [c for c in LEVEL_ORDER if c in classes and LEVEL_ORDER.index(c) > _rank(level)]
    holding: list[str] = []
    if higher:
        contrib = np.asarray(model.predict(x, pred_contrib=True))[0]
        nf = len(names)
        if len(classes) == 2:
            row = contrib[:nf]  # 두 번째 클래스 쪽 점수 기여도
            if higher[0] != classes[1]:
                row = -row
        else:
            k = classes.index(higher[0])
            row = contrib[k * (nf + 1) : k * (nf + 1) + nf]
        order = np.argsort(row)
        holding = [names[i] for i in order[:top] if row[i] < 0]
    return SkillPrediction(level, probs, holding)


def _rank(level: str) -> int:
    return LEVEL_ORDER.index(level) if level in LEVEL_ORDER else len(LEVEL_ORDER)
