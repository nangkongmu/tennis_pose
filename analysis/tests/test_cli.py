"""실제 영상으로 끝까지 돌려보는 테스트.

영상과 MediaPipe 모델이 있어야 해서 기본은 건너뛴다. 돌리려면:
  $env:TENNIS_SAMPLE_VIDEO = "data/thetis/forehand_flat/p1_foreflat_s1.avi"   (PowerShell)
  pytest analysis/tests/test_cli.py
"""

import json
import os
from pathlib import Path

import pytest

SAMPLE = os.environ.get("TENNIS_SAMPLE_VIDEO")


@pytest.mark.skipif(not SAMPLE or not Path(SAMPLE).exists(), reason="TENNIS_SAMPLE_VIDEO 없음")
def test_cli_on_real_video(tmp_path):
    from analysis.cli import main

    assert main([SAMPLE, "--out", str(tmp_path), "--keypoints", str(tmp_path / "kp")]) == 0
    stem = Path(SAMPLE).stem
    result = json.loads((tmp_path / f"{stem}_metrics.json").read_text(encoding="utf-8"))
    ph = result["phases"]
    assert ph["backswing_start"] <= ph["backswing_end"] < ph["impact"] <= ph["follow_end"]
    assert (tmp_path / f"{stem}_skeleton.mp4").exists()
