"""기준 스윙(reference_swings)과 실력별 기준 범위(metric_standards)를 DB에 채운다.

원본은 models/reference_{버전}.json, models/standards_{버전}.json 파일이다.
이미 들어 있으면 다시 넣지 않는다 (서버를 여러 번 켜도 안전).
버전이 바뀌면 예전 버전은 지우지 않고 꺼 둔다(is_active=False).
"""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from analysis.scoring import STANDARDS_VERSION
from app.models import MetricStandard, ReferenceSwing

MODELS_DIR = Path(__file__).resolve().parents[3] / "models"
CORE = ("knee_angle_impact", "elbow_angle_impact", "shoulder_rotation_impact",
        "contact_point", "follow_through_height")


def phase_of(code: str) -> str:
    for p in ("backswing", "impact", "follow_through"):
        if code.endswith(p):
            return p
    return "follow_through" if code.startswith("follow_through") else "impact"


def load_json(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def sync_reference_data(db: Session, version: str = STANDARDS_VERSION, models_dir: Path = MODELS_DIR) -> None:
    standards = load_json(models_dir / f"standards_{version}.json")
    ref = load_json(models_dir / f"reference_{version}.json")

    if standards and not db.scalar(select(MetricStandard.id).where(MetricStandard.version == version).limit(1)):
        weights = standards.get("weights", {})
        for level, block in standards.get("levels", {}).items():
            for code, r in block.get("metrics", {}).items():
                db.add(MetricStandard(
                    version=version, stroke_type=standards.get("stroke", "forehand"), skill_level=level,
                    metric_code=code[:30], phase=phase_of(code), min_value=float(r["min"]),
                    max_value=float(r["max"]), weight=weights.get(code), sample_count=r.get("count"),
                    is_active=True,
                ))
        db.execute(update(MetricStandard).where(
            MetricStandard.stroke_type == standards.get("stroke", "forehand"), MetricStandard.version != version,
        ).values(is_active=False))

    path = f"models/reference_{version}.json"
    if ref and not db.scalar(select(ReferenceSwing.id).where(ReferenceSwing.keypoints_path == path)):
        level = ref.get("level", "advanced")
        ranges = {}
        if standards and level in standards.get("levels", {}):
            m = standards["levels"][level]["metrics"]
            ranges = {c: [m[c]["min"], m[c]["max"]] for c in CORE if c in m}
        db.add(ReferenceSwing(
            name=ref.get("title") or f"포핸드 기준 스윙 ({version})", stroke_type=ref.get("stroke", "forehand"),
            dominant_hand="right", keypoints_path=path, metric_ranges=ranges, is_active=True,
        ))
        db.execute(update(ReferenceSwing).where(
            ReferenceSwing.stroke_type == ref.get("stroke", "forehand"), ReferenceSwing.keypoints_path != path,
            ReferenceSwing.keypoints_path.like("models/reference_%"),
        ).values(is_active=False))
    db.commit()


def active_reference(db: Session, stroke_type: str = "forehand") -> ReferenceSwing | None:
    return db.scalar(
        select(ReferenceSwing)
        .where(ReferenceSwing.stroke_type == stroke_type, ReferenceSwing.is_active.is_(True))
        .order_by(ReferenceSwing.id.desc())
        .limit(1)
    )


def reference_motion(ref: ReferenceSwing, repo_root: Path = MODELS_DIR.parent) -> dict | None:
    """기준 스윙의 2D 동작 (정규화 관절 좌표 60프레임 + 각도 곡선). 앱의 모범 동작 재생용.

    reference_{버전}_back.json 이 있으면 '뒤에서 본 모습'(보기 전용)도 back 에 담는다.
    """
    if not ref.keypoints_path or not ref.keypoints_path.startswith("models/"):
        return None
    data = load_json(repo_root / ref.keypoints_path)
    if data is None:
        return None
    keys = ("pose", "curves", "impact_pos", "backswing_end_pos", "provisional", "duration_sec")
    motion = {k: data.get(k) for k in keys}
    back = load_json((repo_root / ref.keypoints_path).with_name(f"{Path(ref.keypoints_path).stem}_back.json"))
    motion["back"] = {k: back.get(k) for k in keys} if back else None
    return motion
