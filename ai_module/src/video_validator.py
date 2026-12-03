"""
Video Input Validation Module for Mallakhamb AI Analysis.

Validates uploaded or dataset video files before pose estimation:
- File existence, non-empty size, supported container extension
- OpenCV readability and actual frame decodability
- Resolution, aspect ratio, orientation (portrait / landscape / square)
- Frame rate (FPS) and duration sanity checks
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2


SUPPORTED_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
MIN_DURATION_ERROR_SECONDS = 0.5
MIN_DURATION_WARN_SECONDS = 1.5
MAX_DURATION_WARN_SECONDS = 120.0
MIN_FPS_WARN = 15.0
MIN_SHORT_SIDE_WARN = 360


def _determine_orientation(width: int, height: int) -> str:
    if height > width:
        return "portrait"
    if width > height:
        return "landscape"
    return "square"


def validate_video(video_path: str | Path) -> dict[str, Any]:
    """
    Validate a video file and extract technical metadata.

    Returns a dictionary with:
    - is_valid: bool
    - status: 'valid' | 'valid_with_warnings' | 'invalid'
    - errors: list[str]
    - warnings: list[str]
    - metadata: dict with filename, width, height, orientation, fps, total_frames, duration_seconds, file_size_bytes
    """
    path = Path(video_path)
    errors: list[str] = []
    warnings: list[str] = []
    metadata: dict[str, Any] = {
        "filename": path.name,
        "path": str(path),
        "extension": path.suffix.lower(),
        "file_size_bytes": 0,
        "width": 0,
        "height": 0,
        "orientation": "unknown",
        "fps": 0.0,
        "total_frames": 0,
        "duration_seconds": 0.0,
    }

    if not path.exists() or not path.is_file():
        errors.append(f"Video file not found: {path.name}")
        return {
            "is_valid": False,
            "status": "invalid",
            "errors": errors,
            "warnings": warnings,
            "metadata": metadata,
        }

    file_size = path.stat().st_size
    metadata["file_size_bytes"] = int(file_size)
    if file_size == 0:
        errors.append("Video file is empty (0 bytes).")
        return {
            "is_valid": False,
            "status": "invalid",
            "errors": errors,
            "warnings": warnings,
            "metadata": metadata,
        }

    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        warnings.append(
            f"Unusual video extension '{path.suffix.lower()}'; attempting to decode anyway."
        )

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        cap.release()
        errors.append("Could not open or decode the video file.")
        return {
            "is_valid": False,
            "status": "invalid",
            "errors": errors,
            "warnings": warnings,
            "metadata": metadata,
        }

    try:
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        raw_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        raw_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

        ok, first_frame = cap.read()
        if not ok or first_frame is None:
            errors.append("Video contains no decodable frames.")
            return {
                "is_valid": False,
                "status": "invalid",
                "errors": errors,
                "warnings": warnings,
                "metadata": metadata,
            }

        if width <= 0 or height <= 0:
            height, width = first_frame.shape[:2]

        # Count frames manually only when container header omits frame count
        total_frames = raw_frames
        if total_frames <= 0:
            count = 1
            while True:
                has_next, _ = cap.read()
                if not has_next:
                    break
                count += 1
            total_frames = count
            warnings.append("Video container omitted frame count; frames were counted directly.")

        fps = raw_fps
        if fps <= 0 or fps > 240:
            fps = 30.0
            warnings.append(
                "Video frame rate metadata was missing or abnormal; defaulted to 30.0 fps."
            )

        duration = total_frames / fps if fps > 0 else 0.0
        orientation = _determine_orientation(width, height)

        metadata.update(
            {
                "width": width,
                "height": height,
                "orientation": orientation,
                "fps": round(fps, 3),
                "total_frames": int(total_frames),
                "duration_seconds": round(duration, 3),
            }
        )

        if width <= 0 or height <= 0:
            errors.append("Video frame dimensions are invalid.")
        elif min(width, height) < MIN_SHORT_SIDE_WARN:
            warnings.append(
                f"Low video resolution ({width}x{height}); fine limb visibility may be reduced."
            )

        if duration < MIN_DURATION_ERROR_SECONDS or total_frames < 5:
            errors.append(
                f"Video is too short ({duration:.2f}s, {total_frames} frames) for movement analysis."
            )
        elif duration < MIN_DURATION_WARN_SECONDS:
            warnings.append(
                f"Very short clip ({duration:.2f}s); full mount or dismount phases may be incomplete."
            )
        elif duration > MAX_DURATION_WARN_SECONDS:
            warnings.append(
                f"Long clip ({duration:.1f}s); clip may include multiple skills or extra waiting time."
            )

        if 0 < raw_fps < MIN_FPS_WARN:
            warnings.append(
                f"Low frame rate ({raw_fps:.1f} fps); fast turns or catches may have motion blur."
            )
    finally:
        cap.release()

    is_valid = len(errors) == 0
    status = "invalid" if not is_valid else ("valid_with_warnings" if warnings else "valid")
    return {
        "is_valid": is_valid,
        "status": status,
        "errors": errors,
        "warnings": warnings,
        "metadata": metadata,
    }
