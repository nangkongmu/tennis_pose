import numpy as np
import pytest

pytest.importorskip("lightgbm")
joblib = pytest.importorskip("joblib")

from analysis.skill_model import load_skill_model, predict_skill  # noqa: E402


def test_predict_skill_and_reasons(tmp_path):
    from lightgbm import LGBMClassifier

    rng = np.random.default_rng(0)
    n = 80
    knee = np.r_[rng.normal(165, 4, n), rng.normal(135, 4, n)]  # 초급은 무릎을 덜 굽힌다
    noise = rng.normal(0, 1, 2 * n)
    x = np.c_[knee, noise]
    y = np.array(["beginner"] * n + ["advanced"] * n)
    model = LGBMClassifier(n_estimators=30, min_child_samples=5, verbose=-1).fit(x, y)
    bundle = {"model": model, "features": ["knee", "noise"], "classes": list(model.classes_)}
    path = tmp_path / "skill_test.pkl"
    joblib.dump(bundle, path)

    loaded = load_skill_model(path)
    pred = predict_skill(loaded, {"knee": 168.0, "noise": 0.0})
    assert pred.level == "beginner"
    assert pred.probabilities["beginner"] > 0.5
    assert pred.holding_back[0] == "knee"
    assert predict_skill(loaded, {"knee": 132.0, "noise": 0.0}).level == "advanced"


def test_missing_model_returns_none(tmp_path):
    assert load_skill_model(tmp_path / "nope.pkl") is None
