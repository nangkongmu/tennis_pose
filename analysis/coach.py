"""영상 1개 → 점수와 피드백 문장 (분석 파이프라인 전체).

사용법 (저장소 폴더에서):
  python -m analysis.coach data/thetis/forehand_flat/p5_foreflat_s1.avi
  python -m analysis.coach 내영상.mp4 --level intermediate    # 내 실력 직접 지정
  python -m analysis.coach 내영상.mp4 --target advanced       # 비교할 수준 직접 지정

필요한 파일 (training 스크립트가 만든다):
  models/standards_v3.json  100점 기준 범위 (필수)
  models/reference_v3.json  기준 스윙 (있으면 DTW 비교)
  models/skill_v1.pkl       실력 추정 모델 (있으면 --level 없을 때 실력을 추정)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

from analysis.compare import compare_curves  # noqa: E402
from analysis.errors import AnalysisError  # noqa: E402
from analysis.features import FEATURE_KO, SwingData, swing_features  # noqa: E402
from analysis.feedback import make_feedback  # noqa: E402
from analysis.joints import PHASE_KO, STATUS_KO, compare_joints  # noqa: E402
from analysis.pose_extractor import PoseSequence, extract_landmarks  # noqa: E402
from analysis.scoring import LEVEL_KO, LEVELS, STANDARDS_VERSION, load_standards, score_swing  # noqa: E402
from analysis.skill_model import SKILL_VERSION, load_skill_model, predict_skill  # noqa: E402
from analysis.swing_detector import MIN_SWING_SPEED  # noqa: E402

MODELS = Path(__file__).resolve().parent.parent / "models"


def load_pose(video: Path, keypoint_dir: Path) -> PoseSequence:
    path = keypoint_dir / f"{video.stem}.npz"
    if path.exists():
        return PoseSequence.load(path)
    raw = extract_landmarks(video)
    keypoint_dir.mkdir(parents=True, exist_ok=True)
    raw.save(path)
    return raw


def coach(
    raw: PoseSequence,
    level: str | None = None,
    target: str | None = None,
    hand: str = "auto",
    version: str = STANDARDS_VERSION,
    models_dir: Path = MODELS,
) -> dict:
    """관절 좌표 → 실력 추정 → 점수 → 기준 스윙 비교 → 피드백. 결과 dict."""
    standards = load_standards(models_dir / f"standards_{version}.json")
    swing: SwingData = swing_features(raw, hand)
    if swing.phases.peak_speed < MIN_SWING_SPEED:
        raise AnalysisError("영상에서 스윙을 찾지 못했어요. 치는 팔이 잘 보이게 스윙을 다시 찍어 주세요")

    prediction = None
    bundle = load_skill_model(models_dir / f"skill_{SKILL_VERSION}.pkl")
    if bundle is not None:
        prediction = predict_skill(bundle, swing.features)
    user_level = level or (prediction.level if prediction else "beginner")

    score = score_swing(swing.core, standards, user_level, target)

    curve_diffs = []
    ref_path = models_dir / f"reference_{version}.json"
    if ref_path.exists():
        ref = json.loads(ref_path.read_text(encoding="utf-8"))
        curve_diffs = compare_curves(
            swing.curves, ref["curves"], ref["impact_pos"], ref["backswing_end_pos"],
            tolerance=ref.get("curve_tolerance"),
        )

    feedback = make_feedback(score, user_level, curve_diffs)
    return {
        "hand": swing.hand,
        "phases": swing.phases.to_dict(),
        "user_level": user_level,
        "skill_prediction": None if prediction is None else {
            "level": prediction.level,
            "probabilities": prediction.probabilities,
            "holding_back": prediction.holding_back,
        },
        "score": score.to_dict(),
        "curve_diffs": [d.to_dict() for d in curve_diffs],
        "feedback": [f.to_dict() for f in feedback],
        "joints": compare_joints(swing.joints, standards["levels"][score.target_level].get("joints", {})),
        "provisional": score.provisional,
        "standards_version": score.standards_version,
    }


def print_report(name: str, r: dict) -> None:
    s = r["score"]
    print(f"\n=== {name}")
    if r["provisional"]:
        print("  ※ 임시 기준(THETIS 정면 영상)으로 낸 결과라 참고용이에요.")
    p = r["skill_prediction"]
    if p:
        probs = ", ".join(f"{LEVEL_KO.get(k, k)} {v:.0%}" for k, v in p["probabilities"].items())
        print(f"  실력 추정: {LEVEL_KO.get(p['level'], p['level'])} ({probs})")
        if p["holding_back"]:
            names = ", ".join(FEATURE_KO.get(n, n) for n in p["holding_back"])
            print(f"    한 단계 위로 못 간 이유: {names}")
    print(f"  내 실력: {LEVEL_KO.get(r['user_level'])}  →  비교 기준: {LEVEL_KO.get(s['target_level'])}")
    print(f"  총점: {s['total']}점")
    for m in s["metrics"]:
        val = "-" if m["value"] is None else f"{m['value']:.2f}"
        score = "-" if m["score"] is None else f"{m['score']:.0f}점"
        print(f"    {m['name']:<8} {val:>8}  (기준 {m['min']:.2f}~{m['max']:.2f})  {score}")
    print("  관절별 (백스윙 / 임팩트 / 팔로스루):")
    for j in r["joints"]:
        cells = []
        for p in PHASE_KO:
            c = j["phases"][p]
            cells.append("안 보임" if c["value"] is None else f"{c['value']:.0f}° {STATUS_KO[c['status']]}")
        print(f"    {j['name']}: " + " / ".join(cells))
    print("  피드백:")
    for f in r["feedback"]:
        print(f"    {f['priority']}. {f['message']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="스윙 영상 점수와 피드백")
    ap.add_argument("video", help="영상 파일")
    ap.add_argument("--level", choices=LEVELS, default=None, help="내 실력 (없으면 모델로 추정)")
    ap.add_argument("--target", choices=LEVELS, default=None, help="비교할 수준 (기본: 한 단계 위)")
    ap.add_argument("--hand", choices=["auto", "right", "left"], default="auto")
    ap.add_argument("--version", default=STANDARDS_VERSION, help=f"기준 버전 (기본 {STANDARDS_VERSION})")
    ap.add_argument("--keypoints", default="data/keypoints")
    ap.add_argument("--json", default=None, help="결과를 JSON 파일로도 저장")
    args = ap.parse_args(argv)

    video = Path(args.video)
    if not video.exists():
        print(f"파일이 없습니다: {video}")
        return 1
    try:
        raw = load_pose(video, Path(args.keypoints))
        result = coach(raw, args.level, args.target, args.hand, args.version)
    except (FileNotFoundError, AnalysisError) as e:
        print(e)
        return 1
    print_report(video.name, result)
    if args.json:
        Path(args.json).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
