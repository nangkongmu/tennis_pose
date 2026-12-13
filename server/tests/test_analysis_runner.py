import json

import numpy as np

from app.services.analysis_runner import METRIC_MAP, keypoints_json, to_rows


def test_to_rows_maps_codes_and_phases():
    coach_result = {
        "score": {"metrics": [
            {"code": "knee_angle_impact", "value": 162.04, "min": 120.0, "max": 150.0, "score": 54.6},
            {"code": "follow_through_height", "value": None, "min": 0.0, "max": 0.5, "score": None},
        ]},
        "feedback": [{"metric_code": "knee_angle_impact", "priority": 1, "message": "무릎을 더 굽혀요"},
                     {"metric_code": "all", "priority": 2, "message": "좋아요"}],
    }
    metrics, feedbacks = to_rows(coach_result)
    assert (metrics[0].metric_code, metrics[0].phase, metrics[0].score) == ("knee_flexion", "impact", 55)
    assert metrics[0].reference_value == 135.0
    assert (metrics[1].metric_code, metrics[1].phase, metrics[1].value) == ("follow_through", "follow_through", None)
    assert feedbacks[0].metric_code == "knee_flexion" and feedbacks[0].highlight_joint == "knee"
    assert feedbacks[1].metric_code == "all" and feedbacks[1].source == "rule"


def test_metric_codes_fit_db_column():
    assert all(len(code) <= 30 for code, _ in METRIC_MAP.values())


def test_keypoints_json_handles_nan():
    from analysis.pose_extractor import PoseSequence

    lm = np.zeros((2, 33, 4))
    lm[0, 0, 0] = np.nan
    data = keypoints_json(PoseSequence(lm, 30.0, 640, 480))
    text = json.dumps(data)  # NaN 이 있으면 표준 JSON 이 아니다
    assert "NaN" not in text
    assert data["frames"][0][0][0] is None and len(data["frames"]) == 2
