"""
Dynamic Single-Video Mallakhamb Analysis Pipeline.

Runs the full AI/ML pipeline on any user-uploaded video:
  1. Pose Detection (MediaPipe PoseLandmarker)
  2. Posture Analysis (joint angles, alignment, smoothing — backend only)
  3. Movement Feature Extraction (velocities, symmetry, variability — backend only)
  4. Hold & Steadiness Check (backend only)
  5. Explainable Judge Reasoning (plain-language Judge Review JSON)

Technical CSVs and research JSONs are saved separately under `<review_dir>/research/`
for MCA research evaluation, while `judge_review.json` drives the multi-page
Judge Performance Review UI.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pipeline import analyze_video
from pose_detection import detect_pose_for_video
from cop_reference import load_cop_reference


AI_MODULE_DIR = Path(__file__).resolve().parents[1]
DYNAMIC_REVIEWS_DIR = AI_MODULE_DIR / "outputs" / "dynamic_reviews"


def load_cop_data() -> dict[str, Any]:
    return load_cop_reference()


def analyze_uploaded_video(
    video_bytes: bytes,
    original_filename: str,
    apparatus: str = "Rope",
    action: str = "auto",
    declared_element: str = "",
) -> dict[str, Any]:
    """
    Save uploaded video bytes and delegate to the unified `pipeline.analyze_video(...)`.
    Preserved for backward compatibility with legacy callers.
    """
    import uuid
    from datetime import datetime

    DYNAMIC_REVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    review_id = f"REV_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    review_dir = DYNAMIC_REVIEWS_DIR / review_id
    review_dir.mkdir(parents=True, exist_ok=True)

    ext = Path(original_filename).suffix.lower() or ".mp4"
    if ext not in (".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"):
        ext = ".mp4"
    video_path = review_dir / f"input_video{ext}"
    with open(video_path, "wb") as vf:
        vf.write(video_bytes)

    report, _ = analyze_video(
        video_path=video_path,
        apparatus=apparatus,
        category=action,
        declared_element=declared_element,
        video_id=review_id,
        output_dir=review_dir,
        json_out=review_dir / "judge_review.json",
    )
    return report


if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) == 4 and sys.argv[1] == "--pose-only":
        info = detect_pose_for_video(Path(sys.argv[2]), Path(sys.argv[3]))
        print(json.dumps(info))
