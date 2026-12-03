
import cv2
import numpy as np
import pandas as pd
from pathlib import Path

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

# ==========================================
# FEATURES USED FOR ANALYSIS
# ==========================================

ANGLE_COLUMNS = [
    "left_elbow_angle_smoothed",
    "right_elbow_angle_smoothed",
    "left_knee_angle_smoothed",
    "right_knee_angle_smoothed"
]

BODY_COLUMNS = [
    "shoulder_alignment_smoothed",
    "hip_alignment_smoothed",
    "torso_lean_smoothed"
]


# ==========================================
# GET VIDEO FRAME RATE
# ==========================================

def get_video_fps(video_path):

    capture = cv2.VideoCapture(str(video_path))

    if not capture.isOpened():
        capture.release()
        raise ValueError(f"Cannot open video: {video_path}")

    fps = capture.get(cv2.CAP_PROP_FPS)

    capture.release()

    if not np.isfinite(fps) or fps <= 0:
        raise ValueError(f"Invalid video FPS: {video_path}")

    return fps


def extract_movement_dataframe(posture_df: pd.DataFrame, fps: float) -> pd.DataFrame:
    """
    Compute time-normalized joint angular speeds, left-right symmetry differences,
    alignment deviations, and 1-second posture variability from posture measurements.
    """
    if fps <= 0 or not np.isfinite(fps):
        fps = 30.0

    df = posture_df.copy()

    required_columns = ["frame"] + ANGLE_COLUMNS + BODY_COLUMNS
    missing = [column for column in required_columns if column not in df.columns]
    if missing:
        raise ValueError(f"Missing posture columns: {missing}")

    if df.empty:
        extra = [
            "timestamp_seconds",
            "left_elbow_angle_change_deg_per_sec",
            "right_elbow_angle_change_deg_per_sec",
            "left_knee_angle_change_deg_per_sec",
            "right_knee_angle_change_deg_per_sec",
            "elbow_symmetry_difference",
            "knee_symmetry_difference",
            "shoulder_alignment_deviation",
            "hip_alignment_deviation",
            "torso_lean_magnitude",
            "mean_joint_movement_speed",
            "posture_variability_1sec",
        ]
        for col in extra:
            df[col] = pd.Series(dtype=float)
        return df

    df = df.sort_values("frame").reset_index(drop=True)
    df["timestamp_seconds"] = df["frame"] / fps

    time_difference = df["timestamp_seconds"].diff().replace(0, np.nan)
    frame_gap = df["frame"].diff()
    max_gap_frames = max(3, int(round(fps * 0.25)))

    velocity_columns = []
    for column in ANGLE_COLUMNS:
        feature_name = column.replace("_smoothed", "_change_deg_per_sec")
        vel = pd.to_numeric(df[column], errors="coerce").diff() / time_difference
        # Do not fabricate velocity spikes across prolonged missing-pose gaps
        vel = vel.where(frame_gap <= max_gap_frames)
        df[feature_name] = vel
        velocity_columns.append(feature_name)

    df["elbow_symmetry_difference"] = (
        pd.to_numeric(df["left_elbow_angle_smoothed"], errors="coerce")
        - pd.to_numeric(df["right_elbow_angle_smoothed"], errors="coerce")
    ).abs()

    df["knee_symmetry_difference"] = (
        pd.to_numeric(df["left_knee_angle_smoothed"], errors="coerce")
        - pd.to_numeric(df["right_knee_angle_smoothed"], errors="coerce")
    ).abs()

    df["shoulder_alignment_deviation"] = pd.to_numeric(
        df["shoulder_alignment_smoothed"], errors="coerce"
    ).abs()

    df["hip_alignment_deviation"] = pd.to_numeric(
        df["hip_alignment_smoothed"], errors="coerce"
    ).abs()

    df["torso_lean_magnitude"] = pd.to_numeric(
        df["torso_lean_smoothed"], errors="coerce"
    ).abs()

    df["mean_joint_movement_speed"] = df[velocity_columns].abs().mean(axis=1)

    torso_var_col = (
        "torso_vertical_angle_smoothed"
        if "torso_vertical_angle_smoothed" in df.columns
        else "torso_lean_smoothed"
    )
    variability_cols = ANGLE_COLUMNS + [
        "shoulder_alignment_smoothed",
        "hip_alignment_smoothed",
        torso_var_col,
    ]
    measurement_data = df[variability_cols].apply(pd.to_numeric, errors="coerce").copy()
    measurement_data.index = pd.to_timedelta(df["timestamp_seconds"], unit="s")
    minimum_samples = max(3, int(fps * 0.5))

    df["posture_variability_1sec"] = (
        measurement_data
        .rolling("1s", min_periods=minimum_samples)
        .std()
        .mean(axis=1)
        .to_numpy()
    )

    return df


# ==========================================
# EXTRACT MOVEMENT FEATURES
# ==========================================

def extract_features(video_id, video_path, action):

    print(f"\nProcessing movement features: {video_id}")

    video_folder = next(
        PROCESSED_DIR.glob(f"{video_id}_*"),
        None
    )

    if video_folder is None:
        raise FileNotFoundError(
            f"Processed folder not found for {video_id}"
        )

    posture_file = video_folder / "posture_analysis.csv"

    if not posture_file.exists():
        raise FileNotFoundError(
            f"Posture CSV not found: {posture_file}"
        )

    fps = get_video_fps(video_path)

    df = pd.read_csv(posture_file)
    df = extract_movement_dataframe(df, fps)

    output_file = video_folder / "movement_features.csv"

    df.to_csv(output_file, index=False)

    print(f"Action: {action}")
    print(f"FPS: {fps:.2f}")
    print(f"Frames analysed: {len(df)}")
    print(f"Features generated: {len(df.columns)}")
    print(f"Saved: {output_file}")

    return True


# ==========================================
# BATCH PROCESS ALL ROPE VIDEOS
# ==========================================

def main():

    print("\nMALLAKHAMB ROPE - MOVEMENT FEATURE EXTRACTION")
    print("=" * 55)

    inventory = pd.read_csv(
        INVENTORY_PATH,
        encoding="utf-8-sig"
    )

    successful = 0
    failed = 0

    for _, video in inventory.iterrows():

        video_id = str(video["video_id"]).strip()
        filename = str(video["filename"]).strip()
        action = str(video["action"]).strip().lower()

        if action not in ("mount", "dismount"):
            print(f"Skipping invalid action: {video_id}")
            failed += 1
            continue

        video_path = DATA_DIR / f"{action}s" / filename

        try:
            result = extract_features(
                video_id,
                video_path,
                action
            )

            if result:
                successful += 1

        except Exception as error:
            print(f"FAILED: {video_id}")
            print(f"Reason: {error}")
            failed += 1

    print("\n" + "=" * 55)
    print("MOVEMENT FEATURE EXTRACTION SUMMARY")
    print("=" * 55)

    print(f"Total videos: {len(inventory)}")
    print(f"Successfully processed: {successful}")
    print(f"Failed: {failed}")

    print("\nMovement feature extraction completed!")


if __name__ == "__main__":
    main()
