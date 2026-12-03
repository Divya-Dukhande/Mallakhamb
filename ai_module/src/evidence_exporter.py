"""
Explainable Evidence Frame Exporter for Mallakhamb Video Review.

Saves annotated video frames (JPEG) for key movement moments and possible
execution faults so human judges can immediately inspect the visual evidence
behind every timestamped observation.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import cv2


def _slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", text.lower()).strip("_")
    return cleaned[:40] or "moment"


def _draw_label_banner(frame, header: str, subheader: str, accent_bgr: tuple[int, int, int]) -> Any:
    """Draw a clean, readable non-technical banner at the top of an evidence frame."""
    annotated = frame.copy()
    h, w = annotated.shape[:2]
    banner_h = max(56, min(88, int(h * 0.085)))

    overlay = annotated.copy()
    cv2.rectangle(overlay, (0, 0), (w, banner_h), (18, 28, 45), -1)
    cv2.addWeighted(overlay, 0.78, annotated, 0.22, 0, annotated)
    cv2.rectangle(annotated, (0, banner_h - 4), (w, banner_h), accent_bgr, -1)

    font = cv2.FONT_HERSHEY_SIMPLEX
    scale_main = max(0.45, min(0.85, w / 950.0))
    scale_sub = max(0.38, min(0.65, w / 1200.0))
    thickness = 2 if w >= 720 else 1

    cv2.putText(
        annotated,
        header[:70],
        (14, int(banner_h * 0.44)),
        font,
        scale_main,
        (255, 255, 255),
        thickness,
        cv2.LINE_AA,
    )
    if subheader:
        cv2.putText(
            annotated,
            subheader[:90],
            (14, int(banner_h * 0.80)),
            font,
            scale_sub,
            (215, 228, 245),
            1,
            cv2.LINE_AA,
        )
    return annotated


def export_evidence_frames(
    video_path: str | Path,
    evidence_dir: str | Path,
    requests: list[dict[str, Any]],
    fps: float,
) -> dict[str, str]:
    """
    Extract and annotate video frames for requested timestamps.

    Each item in `requests` should have:
    - key: unique identifier string
    - timestamp_seconds: float
    - title: short plain-language label
    - subtitle: short context string (optional)
    - severity: 'fault' | 'hold' | 'phase' (controls accent bar color)

    Returns a mapping `{key: absolute_file_path_str}` for successfully saved frames.
    """
    src = Path(video_path)
    out_dir = Path(evidence_dir)
    if not src.exists() or not requests:
        return {}

    cap = cv2.VideoCapture(str(src))
    if not cap.isOpened():
        return {}

    out_dir.mkdir(parents=True, exist_ok=True)
    safe_fps = fps if (fps and fps > 0) else float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    if safe_fps <= 0:
        safe_fps = 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

    saved: dict[str, str] = {}
    accent_map = {
        "fault": (0, 165, 255),    # Amber
        "caution": (60, 60, 235),  # Red-orange
        "hold": (80, 190, 90),     # Green
        "phase": (235, 160, 50),   # Blue
    }

    try:
        for req in requests:
            key = str(req["key"])
            ts = max(0.0, float(req.get("timestamp_seconds") or 0.0))
            frame_idx = int(round(ts * safe_fps))
            if total_frames > 0:
                frame_idx = min(max(0, frame_idx), total_frames - 1)

            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue

            title = str(req.get("title") or "Evidence Frame")
            subtitle = str(req.get("subtitle") or "")
            severity = str(req.get("severity") or "phase")
            accent = accent_map.get(severity, (235, 160, 50))

            header = f"[{ts:.2f}s] {title}"
            annotated = _draw_label_banner(frame, header, subtitle, accent)

            filename = f"{_slugify(key)}_{ts:.2f}s.jpg"
            dest = out_dir / filename
            if cv2.imwrite(str(dest), annotated):
                saved[key] = str(dest.resolve())
    finally:
        cap.release()

    return saved
