from analysis.compare import CurveDiff
from analysis.feedback import make_feedback, metric_message
from analysis.scoring import MetricScore, ScoreResult


def m(code, value, lo, hi, direction, dev, w=1.0):
    return MetricScore(code, code, value, lo, hi, 50.0, dev, direction, w)


def result(metrics):
    return ScoreResult("advanced", 70.0, metrics, "v1", True)


ALL_BAD = [
    m("knee_angle_impact", 158, 130, 145, "high", 0.9),
    m("elbow_angle_impact", 170, 120, 155, "high", 0.4),
    m("shoulder_rotation_impact", 10, 25, 50, "low", 0.6),
    m("contact_point", -0.1, 0.1, 0.4, "low", 0.7),
    m("follow_through_height", 0.2, 0.7, 1.1, "low", 1.0),
]


def test_beginner_gets_two_items_without_numbers():
    items = make_feedback(result(ALL_BAD), "beginner")
    assert len(items) == 2
    assert [i.priority for i in items] == [1, 2]
    for i in items:
        assert not any(ch.isdigit() for ch in i.message)
        assert i.source == "rule"
    # 초급은 무릎·타점 가산 → 무릎(0.9×1.5)이 팔로스루(1.0)보다 먼저
    assert items[0].metric_code == "knee_angle_impact"


def test_intermediate_gets_three_items_with_numbers():
    items = make_feedback(result(ALL_BAD), "intermediate")
    assert len(items) == 3
    assert items[0].metric_code == "follow_through_height"  # 1.0 × 1.5
    knee = metric_message(ALL_BAD[0], "intermediate")
    assert knee == "임팩트 때 무릎이 158°예요. 145° 정도로 낮추면 하체 힘을 더 쓸 수 있어요."


def test_advanced_adds_range_and_dtw_detail():
    diffs = [CurveDiff("shoulder_rotation", -12.0, 12.0, "backswing", -15.0)]
    items = make_feedback(result(ALL_BAD), "advanced", diffs)
    assert len(items) == 4  # 3개 + 세부 구간
    assert "목표 범위" in items[0].message
    assert items[-1].message.startswith("기준 스윙과 비교하면 백스윙에서 어깨가 덜 돌아가 있어요")


def test_small_dtw_difference_is_ignored():
    diffs = [CurveDiff("knee_angle", 2.0, 2.0, "forward", 3.0)]
    items = make_feedback(result(ALL_BAD), "advanced", diffs)
    assert len(items) == 3


def test_praise_when_everything_ok():
    ok = [m("knee_angle_impact", 140, 130, 145, "ok", 0.0)]
    items = make_feedback(result(ok), "beginner")
    assert len(items) == 1 and items[0].metric_code == "all"


def test_weight_changes_order():
    metrics = [
        m("elbow_angle_impact", 170, 120, 155, "high", 0.5, w=3.0),
        m("contact_point", -0.1, 0.1, 0.4, "low", 0.7, w=0.5),
    ]
    items = make_feedback(result(metrics), "intermediate")
    assert items[0].metric_code == "elbow_angle_impact"


def test_target_angle_rounds_toward_inside_range():
    knee = m("knee_angle_impact", 173, 132.4, 163.6, "high", 0.3)
    assert "160°" in metric_message(knee, "intermediate")  # 165°는 범위 밖이라 안 됨
    low = m("knee_angle_impact", 120, 132.4, 163.6, "low", 0.3)
    assert "135°" in metric_message(low, "intermediate")


def test_target_stays_inside_narrow_range():
    """범위가 5°보다 좁아도 목표 각도가 범위를 벗어나지 않는다."""
    low = m("knee_angle_impact", 140, 156, 159, "low", 1.0)
    assert "156° 정도로" in metric_message(low, "intermediate")  # 올림하면 160°(범위 밖)


def test_curve_feedback_is_silent_within_pro_own_variation():
    """선수 자신의 스윙끼리도 나는 차이면 지적하지 않는다."""
    score = ScoreResult(target_level="pro", total=100.0)
    diff = CurveDiff("elbow_angle", 20.0, 20.0, "forward", 30.0, normal_diff=25.0)
    assert [f.metric_code for f in make_feedback(score, "advanced", [diff])] == ["all"]
    diff.normal_diff = 10.0
    assert [f.metric_code for f in make_feedback(score, "advanced", [diff])] == ["curve_elbow_angle"]


def test_no_full_praise_when_some_metrics_are_missing():
    """못 잰 지표가 있으면 '모든 지표가 범위 안'이라고 하지 않는다."""
    ok = m("elbow_angle_impact", 160, 130, 170, "ok", 0.0)
    hidden = MetricScore("contact_point", "타점", None, 0.1, 0.4, None, 0.0, "missing", 1.0)
    for level in ("beginner", "intermediate", "advanced"):
        items = make_feedback(result([ok, hidden]), level)
        assert [i.metric_code for i in items] == ["all"]
        assert "타점 항목은 잘 보이지 않아" in items[0].message
