import numpy as np
import pandas as pd
import pytest

from analysis.features import FEATURE_NAMES
from analysis.joints import JOINT_COLUMNS, JOINT_NAMES
from analysis.scoring import CORE_COLUMNS
from training.common import load_excluded, person_from_name, thetis_skill
from training.standards import choose_rows, level_ranges


def test_person_and_thetis_labels():
    assert person_from_name("kim_01") == "kim"
    assert thetis_skill("p1") == "beginner"
    assert thetis_skill("p31") == "beginner"
    assert thetis_skill("p32") == "advanced"
    assert thetis_skill("x") is None


def test_load_excluded(tmp_path):
    p = tmp_path / "excluded.txt"
    p.write_text("kim_01.mp4  # 관절 튐\n\n# 주석\nlee_02\n", encoding="utf-8")
    assert load_excluded(p) == {"kim_01", "lee_02"}


def frame(source="raw"):
    rows = []
    for skill, center in (("beginner", 160.0), ("advanced", 135.0)):
        for i in range(8):
            r = {n: float(i) for n in FEATURE_NAMES + CORE_COLUMNS + JOINT_COLUMNS}
            r["core_knee_angle_impact"] = center + i
            rows.append({"name": f"{skill}_{i}", "skill": skill, "person": f"{skill}{i % 4}", "source": source, **r})
    return pd.DataFrame(rows)


def test_level_ranges_are_quartiles():
    levels = level_ranges(frame())
    knee = levels["beginner"]["metrics"]["knee_angle_impact"]
    assert knee["min"] == pytest.approx(np.percentile(160 + np.arange(8), 25))
    assert knee["max"] == pytest.approx(np.percentile(160 + np.arange(8), 75))
    assert levels["advanced"]["people"] == 4
    assert list(levels["advanced"]["joints"]) == JOINT_NAMES


def test_core_ranges_use_values_measured_like_scoring():
    """채점은 SwingData.core 로 하므로 기준 범위도 core_ 열로 만들어야 한다 (특징값과 재는 방법이 다름)."""
    df = frame()
    df["elbow_angle_impact"], df["core_elbow_angle_impact"] = 40.0, 160.0
    metrics = level_ranges(df)["beginner"]["metrics"]
    assert metrics["elbow_angle_impact"]["median"] == 160.0
    assert metrics["elbow_angle_backswing"]["median"] == 3.5  # 나머지는 특징값 그대로


def test_choose_rows_prefers_raw_over_thetis():
    df = pd.concat([frame("raw"), frame("thetis")])
    rows, provisional = choose_rows(df, include_thetis=False)
    assert set(rows["source"]) == {"raw"} and not provisional
    rows, provisional = choose_rows(frame("thetis"), include_thetis=False)
    assert provisional


def test_core_weights_mean_one_and_floor():
    from analysis.scoring import CORE_METRICS
    from training.train import MIN_WEIGHT, core_weights

    imp = {c: 0.0 for c in CORE_METRICS}
    imp["knee_angle_impact"] = 1.0
    imp["contact_point"] = 0.5
    w = core_weights(imp)
    assert np.mean(list(w.values())) == pytest.approx(1.0, abs=0.01)
    assert w["knee_angle_impact"] > w["contact_point"] > w["elbow_angle_impact"]
    assert min(w.values()) > 0
    assert core_weights({}) == {c: 1.0 for c in CORE_METRICS}
    assert MIN_WEIGHT > 0
