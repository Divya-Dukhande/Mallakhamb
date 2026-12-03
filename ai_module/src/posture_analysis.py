
import csv
import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pandas as pd

# ==========================================
# PROJECT PATHS
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "ai_module" / "data" / "rope"

INVENTORY_PATH = DATA_DIR / "video_inventory.csv"

PROCESSED_DIR = (
    PROJECT_ROOT / "ai_module" / "outputs" /
    "rope" / "processed"
)

KEY_LANDMARK_NAMES = [
    "LEFT_SHOULDER", "RIGHT_SHOULDER",
    "LEFT_ELBOW", "RIGHT_ELBOW",
    "LEFT_WRIST", "RIGHT_WRIST",
    "LEFT_HIP", "RIGHT_HIP",
    "LEFT_KNEE", "RIGHT_KNEE",
    "LEFT_ANKLE", "RIGHT_ANKLE",
]

MEASUREMENT_COLUMNS = [
    "left_elbow_angle",
    "right_elbow_angle",
    "left_knee_angle",
    "right_knee_angle",
    "shoulder_alignment",
    "hip_alignment",
    "torso_lean",
    "torso_vertical_angle",
]


# ==========================================
# CALCULATE ANGLE BETWEEN THREE BODY POINTS
# ==========================================

def calculate_angle(point1, point2, point3):

    if point1 is None or point2 is None or point3 is None:
        return None

    ax = point1[0] - point2[0]
    ay = point1[1] - point2[1]

    bx = point3[0] - point2[0]
    by = point3[1] - point2[1]

    magnitude_a = math.sqrt(ax**2 + ay**2)
    magnitude_b = math.sqrt(bx**2 + by**2)

    if magnitude_a < 5 or magnitude_b < 5:
        return None

    dot_product = ax * bx + ay * by

    cosine = dot_product / (magnitude_a * magnitude_b)

    cosine = max(-1, min(1, cosine))

    angle = math.degrees(math.acos(cosine))

    if not math.isfinite(angle):
        return None

    return round(angle, 2)


# ==========================================
# GET LANDMARK PIXEL COORDINATES
# ==========================================

def get_point(landmarks, landmark_name, width, height):

    if landmark_name not in landmarks.index:
        return None

    landmark = landmarks.loc[landmark_name]

    visibility = landmark["visibility"]

    if pd.isna(visibility) or visibility < 0.5:
        return None

    x = landmark["x"]
    y = landmark["y"]

    if pd.isna(x) or pd.isna(y):
        return None

    x = float(x) * width
    y = float(y) * height

    return (x, y)


# ==========================================
# GET LANDMARK VISIBILITY
# ==========================================

def get_visibility(landmarks, landmark_name):

    if landmark_name not in landmarks.index:
        return None

    visibility = landmarks.loc[landmark_name, "visibility"]

    if pd.isna(visibility):
        return None

    return round(float(visibility), 3)


# ==========================================
# CALCULATE SHOULDER AND HIP ALIGNMENT
# ==========================================

def calculate_alignment(left_point, right_point):

    if left_point is None or right_point is None:
        return None

    dx = right_point[0] - left_point[0]
    dy = right_point[1] - left_point[1]

    angle = math.degrees(math.atan2(dy, dx))

    angle = (angle + 90) % 180 - 90

    return round(angle, 2)


def _circular_median_smooth(series: pd.Series, period_deg: float, window: int = 5) -> pd.Series:
    """
    Smooth periodic angles without wrap-around spikes at +/-180 or +/-90 degrees.
    Uses rolling median on sin/cos components scaled to `period_deg`.
    """
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().sum() == 0:
        return numeric

    scale = 360.0 / period_deg
    rad = np.deg2rad(numeric * scale)
    sin_s = pd.Series(np.sin(rad), index=series.index).rolling(window=window, center=True, min_periods=1).median()
    cos_s = pd.Series(np.cos(rad), index=series.index).rolling(window=window, center=True, min_periods=1).median()

    smoothed_deg = np.rad2deg(np.arctan2(sin_s, cos_s)) / scale
    return pd.Series(np.round(smoothed_deg, 2), index=series.index).where(numeric.notna())


def analyze_posture_dataframe(
    video_id: str,
    landmarks_df: pd.DataFrame,
    width: int,
    height: int,
) -> pd.DataFrame:
    """Compute joint angles, body alignment, visibility, and smoothed posture metrics."""
    if landmarks_df is None or landmarks_df.empty:
        cols = (
            ["video_id", "frame"]
            + MEASUREMENT_COLUMNS
            + [n.lower() + "_visibility" for n in KEY_LANDMARK_NAMES]
            + [c + "_smoothed" for c in MEASUREMENT_COLUMNS]
        )
        return pd.DataFrame(columns=cols)

    results = []
    for frame_number, frame_data in landmarks_df.groupby("frame"):
        landmarks = frame_data.set_index("landmark_name")

        landmark_visibility = {
            name.lower() + "_visibility": get_visibility(landmarks, name)
            for name in KEY_LANDMARK_NAMES
        }

        left_shoulder = get_point(landmarks, "LEFT_SHOULDER", width, height)
        right_shoulder = get_point(landmarks, "RIGHT_SHOULDER", width, height)
        left_elbow = get_point(landmarks, "LEFT_ELBOW", width, height)
        right_elbow = get_point(landmarks, "RIGHT_ELBOW", width, height)
        left_wrist = get_point(landmarks, "LEFT_WRIST", width, height)
        right_wrist = get_point(landmarks, "RIGHT_WRIST", width, height)
        left_hip = get_point(landmarks, "LEFT_HIP", width, height)
        right_hip = get_point(landmarks, "RIGHT_HIP", width, height)
        left_knee = get_point(landmarks, "LEFT_KNEE", width, height)
        right_knee = get_point(landmarks, "RIGHT_KNEE", width, height)
        left_ankle = get_point(landmarks, "LEFT_ANKLE", width, height)
        right_ankle = get_point(landmarks, "RIGHT_ANKLE", width, height)

        left_elbow_angle = calculate_angle(left_shoulder, left_elbow, left_wrist)
        right_elbow_angle = calculate_angle(right_shoulder, right_elbow, right_wrist)
        left_knee_angle = calculate_angle(left_hip, left_knee, left_ankle)
        right_knee_angle = calculate_angle(right_hip, right_knee, right_ankle)

        shoulder_alignment = calculate_alignment(left_shoulder, right_shoulder)
        hip_alignment = calculate_alignment(left_hip, right_hip)

        torso_lean = None
        torso_vertical_angle = None
        if all(p is not None for p in (left_shoulder, right_shoulder, left_hip, right_hip)):
            shoulder_mid_x = (left_shoulder[0] + right_shoulder[0]) / 2.0
            shoulder_mid_y = (left_shoulder[1] + right_shoulder[1]) / 2.0
            hip_mid_x = (left_hip[0] + right_hip[0]) / 2.0
            hip_mid_y = (left_hip[1] + right_hip[1]) / 2.0

            dx = hip_mid_x - shoulder_mid_x
            dy = hip_mid_y - shoulder_mid_y
            if math.hypot(dx, dy) >= 5.0:
                torso_lean = round(math.degrees(math.atan2(dx, dy)), 2)
                torso_vertical_angle = round(abs(torso_lean), 2)

        results.append(
            {
                "video_id": video_id,
                "frame": int(frame_number),
                "left_elbow_angle": left_elbow_angle,
                "right_elbow_angle": right_elbow_angle,
                "left_knee_angle": left_knee_angle,
                "right_knee_angle": right_knee_angle,
                "shoulder_alignment": shoulder_alignment,
                "hip_alignment": hip_alignment,
                "torso_lean": torso_lean,
                "torso_vertical_angle": torso_vertical_angle,
                **landmark_visibility,
            }
        )

    output_df = pd.DataFrame(results).sort_values("frame").reset_index(drop=True)

    linear_columns = [
        "left_elbow_angle",
        "right_elbow_angle",
        "left_knee_angle",
        "right_knee_angle",
        "torso_vertical_angle",
    ]
    for column in linear_columns:
        output_df[column + "_smoothed"] = (
            pd.to_numeric(output_df[column], errors="coerce")
            .rolling(window=5, center=True, min_periods=1)
            .median()
            .where(output_df[column].notna())
        )

    output_df["shoulder_alignment_smoothed"] = _circular_median_smooth(
        output_df["shoulder_alignment"], period_deg=180.0, window=5
    )
    output_df["hip_alignment_smoothed"] = _circular_median_smooth(
        output_df["hip_alignment"], period_deg=180.0, window=5
    )
    output_df["torso_lean_smoothed"] = _circular_median_smooth(
        output_df["torso_lean"], period_deg=360.0, window=5
    )

    return output_df


def assess_landmark_quality(
    landmarks_df: pd.DataFrame | None,
    posture_df: pd.DataFrame,
    total_video_frames: int,
) -> dict[str, Any]:
    """
    Evaluate pose landmark detection coverage, visibility, out-of-frame clipping,
    and missing angle measurements so downstream analysis never overclaims on weak video.
    """
    detected_frames = int(len(posture_df)) if posture_df is not None else 0
    total_frames = max(int(total_video_frames or 0), detected_frames)
    coverage = (detected_frames / total_frames) if total_frames > 0 else 0.0

    if posture_df is None or posture_df.empty:
        return {
            "quality_tier": "insufficient",
            "total_video_frames": total_frames,
            "detected_frames": 0,
            "detection_coverage_ratio": 0.0,
            "mean_visibility": 0.0,
            "upper_body_visibility": 0.0,
            "lower_body_visibility": 0.0,
            "missing_posture_ratio": 1.0,
            "edge_clipped_ratio": 0.0,
            "sufficient_for_element_id": False,
            "sufficient_for_posture": False,
            "limitations": [
                "No reliable athlete pose could be detected in this video."
            ],
        }

    vis_cols = [c for c in posture_df.columns if c.endswith("_visibility")]
    upper_cols = [c for c in vis_cols if any(k in c for k in ("shoulder", "elbow", "wrist"))]
    lower_cols = [c for c in vis_cols if any(k in c for k in ("hip", "knee", "ankle"))]

    mean_vis = float(posture_df[vis_cols].apply(pd.to_numeric, errors="coerce").mean().mean()) if vis_cols else 0.0
    upper_vis = float(posture_df[upper_cols].apply(pd.to_numeric, errors="coerce").mean().mean()) if upper_cols else 0.0
    lower_vis = float(posture_df[lower_cols].apply(pd.to_numeric, errors="coerce").mean().mean()) if lower_cols else 0.0

    smoothed_cols = [c + "_smoothed" for c in MEASUREMENT_COLUMNS if (c + "_smoothed") in posture_df.columns]
    if smoothed_cols:
        missing_ratio = float(posture_df[smoothed_cols].isna().mean().mean())
    else:
        missing_ratio = 1.0

    edge_clipped_ratio = 0.0
    if landmarks_df is not None and not landmarks_df.empty:
        key_lms = landmarks_df[landmarks_df["landmark_name"].isin(KEY_LANDMARK_NAMES)].copy()
        vis_lms = key_lms[pd.to_numeric(key_lms["visibility"], errors="coerce") >= 0.45]
        if not vis_lms.empty:
            clipped_frames = vis_lms[
                (vis_lms["x"] < 0.02) | (vis_lms["x"] > 0.98) | (vis_lms["y"] < 0.02) | (vis_lms["y"] > 0.98)
            ]["frame"].nunique()
            edge_clipped_ratio = float(clipped_frames / max(detected_frames, 1))

    limitations: list[str] = []
    if coverage < 0.70:
        limitations.append(
            f"Athlete pose was only detected in {coverage * 100:.0f}% of frames."
        )
    if mean_vis < 0.72 or upper_vis < 0.65 or lower_vis < 0.65:
        if upper_vis < lower_vis - 0.10:
            limitations.append("Arms or wrists were frequently hidden behind the body or rope.")
        elif lower_vis < upper_vis - 0.10:
            limitations.append("Legs or ankles were partly obscured or out of clear view in several frames.")
        else:
            limitations.append("Body landmarks had reduced visibility during fast turns or occlusions.")
    if edge_clipped_ratio > 0.15:
        limitations.append("The athlete moved close to or partly outside the camera frame edge in parts of the video.")

    if coverage < 0.45 or mean_vis < 0.55:
        tier = "insufficient"
    elif coverage < 0.72 or mean_vis < 0.72 or edge_clipped_ratio > 0.25:
        tier = "limited"
    elif missing_ratio > 0.15 or mean_vis < 0.82 or edge_clipped_ratio > 0.10:
        tier = "fair"
    else:
        tier = "good"

    return {
        "quality_tier": tier,
        "total_video_frames": total_frames,
        "detected_frames": detected_frames,
        "detection_coverage_ratio": round(coverage, 4),
        "mean_visibility": round(mean_vis, 3),
        "upper_body_visibility": round(upper_vis, 3),
        "lower_body_visibility": round(lower_vis, 3),
        "missing_posture_ratio": round(missing_ratio, 4),
        "edge_clipped_ratio": round(edge_clipped_ratio, 4),
        "sufficient_for_element_id": tier in ("good", "fair", "limited") and coverage >= 0.55,
        "sufficient_for_posture": tier in ("good", "fair") or (tier == "limited" and missing_ratio < 0.45),
        "limitations": limitations,
    }


# ==========================================
# ANALYSE ONE VIDEO
# ==========================================

def analyse_video(video_id, video_path):

    print("\n" + "=" * 55)
    print("Posture Analysis:", video_id)
    print("=" * 55)

    video_output_dir = (
        PROCESSED_DIR / f"{video_id}_{video_path.stem}"
    )

    csv_path = video_output_dir / "pose_landmarks.csv"
    output_path = video_output_dir / "posture_analysis.csv"

    if not csv_path.exists():
        print("ERROR: Landmark CSV not found:", csv_path)
        return False

    video = cv2.VideoCapture(str(video_path))

    if not video.isOpened():
        print("ERROR: Original video not found:", video_path)
        return False

    width = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))

    video.release()

    if width <= 0 or height <= 0:
        print("ERROR: Invalid video dimensions.")
        return False

    print(f"Video dimensions: {width} x {height}")

    df = pd.read_csv(csv_path)

    if df.empty:
        print("WARNING: Landmark CSV is empty.")
        return False

    output_df = analyze_posture_dataframe(video_id, df, width, height)
    output_df.to_csv(output_path, index=False)

    print("Posture analysis completed!")
    print("Analysed frames:", len(output_df))
    print("Output saved:", output_path)

    return True


# ==========================================
# BATCH PROCESS ALL ACTIVE VIDEOS
# ==========================================

def main():

    print("\nMALLAKHAMB ROPE - BATCH POSTURE ANALYSIS")
    print("=" * 55)

    if not INVENTORY_PATH.exists():
        raise FileNotFoundError(
            f"Video inventory not found: {INVENTORY_PATH}"
        )

    with open(
        INVENTORY_PATH,
        "r",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        videos = list(csv.DictReader(file))

    if not videos:
        raise ValueError("Video inventory is empty.")

    successful = 0
    failed = 0

    for video in videos:

        video_id = video["video_id"].strip()
        filename = video["filename"].strip()
        action = video["action"].strip().lower()

        if action not in ("mount", "dismount"):
            print("Skipping invalid action:", video_id)
            failed += 1
            continue

        video_path = DATA_DIR / f"{action}s" / filename

        if not video_path.exists():
            print("Original video not found:", video_path)
            failed += 1
            continue

        result = analyse_video(video_id, video_path)

        if result:
            successful += 1
        else:
            failed += 1

    # ==================================
    # BATCH SUMMARY
    # ==================================

    print("\n" + "=" * 55)
    print("BATCH POSTURE ANALYSIS SUMMARY")
    print("=" * 55)

    print("Total videos:", len(videos))
    print("Successfully analysed:", successful)
    print("Failed:", failed)
    print("Results saved in:", PROCESSED_DIR)


# ==========================================
# PROGRAM EXECUTION
# ==========================================

if __name__ == "__main__":
    main()
