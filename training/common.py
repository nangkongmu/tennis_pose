"""학습 스크립트 공통: 경로, 영상 목록, 라벨 읽기.

라벨은 폴더 이름으로 붙인다 (기획서 7-2):
  data/raw/{실력}/{스트로크}/{사람ID}_{번호}.mp4
  예) data/raw/beginner/forehand/kim_01.mp4 → 실력 beginner, 사람 kim

THETIS(공개 데이터셋)는 임시용이다. 정면 촬영이라 측면 기준에는 맞지 않는다.
  data/thetis/forehand_flat/p1_foreflat_s1.avi → p1~p31 초급(beginner), p32~p55 상급(advanced)
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:  # `python training/extract.py` 로 실행해도 analysis 를 찾도록
    sys.path.insert(0, str(ROOT))

DATA = ROOT / "data"
RAW_DIR = DATA / "raw"
THETIS_DIR = DATA / "thetis"
KEYPOINT_DIR = DATA / "keypoints"
PREVIEW_DIR = DATA / "preview"
MANIFEST_PATH = DATA / "manifest.csv"
FEATURES_PATH = DATA / "features.csv"
CURVES_PATH = DATA / "curves.npz"
EXCLUDED_PATH = DATA / "excluded.txt"
MODELS_DIR = ROOT / "models"

VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".m4v"}
SKILLS = ("beginner", "intermediate", "advanced", "pro")
THETIS_BEGINNER_MAX = 31  # p1~p31 초급, p32~ 상급


@dataclass
class VideoItem:
    video: Path
    name: str  # 결과 파일 이름 (영상 파일 이름에서 확장자 뺀 것)
    skill: str
    stroke: str
    person: str
    source: str  # "raw" | "thetis"


def person_from_name(stem: str) -> str:
    """파일 이름 앞부분(첫 '_' 앞)을 사람 ID로 쓴다. kim_01 → kim."""
    return stem.split("_")[0]


def thetis_skill(person: str) -> str | None:
    m = re.fullmatch(r"p(\d+)", person)
    if not m:
        return None
    return "beginner" if int(m.group(1)) <= THETIS_BEGINNER_MAX else "advanced"


def list_raw_videos(raw_dir: Path = RAW_DIR, stroke: str = "forehand") -> list[VideoItem]:
    items = []
    for skill in SKILLS:
        folder = raw_dir / skill / stroke
        if not folder.is_dir():
            continue
        for v in sorted(folder.iterdir()):
            if v.suffix.lower() in VIDEO_EXTS:
                items.append(VideoItem(v, v.stem, skill, stroke, person_from_name(v.stem), "raw"))
    return items


def list_thetis_videos(thetis_dir: Path = THETIS_DIR) -> list[VideoItem]:
    items = []
    if not thetis_dir.is_dir():
        return items
    for v in sorted(thetis_dir.rglob("*")):
        if v.suffix.lower() not in VIDEO_EXTS or "fore" not in v.stem:
            continue
        person = person_from_name(v.stem)
        skill = thetis_skill(person)
        if skill:
            items.append(VideoItem(v, v.stem, skill, "forehand", f"thetis_{person}", "thetis"))
    return items


def load_excluded(path: Path = EXCLUDED_PATH) -> set[str]:
    """data/excluded.txt: 관절이 잘못 잡혀 뺄 영상 이름(확장자 없이), 한 줄에 하나. # 뒤는 주석."""
    if not path.exists():
        return set()
    names = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            names.add(Path(line).stem)
    return names
