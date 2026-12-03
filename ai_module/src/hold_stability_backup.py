
import json
import pandas as pd
import numpy as np

from pathlib import Path


# =====================================================
# 1. PROJECT PATHS
# =====================================================

BASE_DIR = Path(__file__).resolve().parents[2]

INVENTORY_PATH = (
    BASE_DIR / "ai_module" / "data" / "rope" / "video_inventory.csv"
)

PROCESSED_DIR = (
    BASE_DIR / "ai_module" / "outputs" / "rope" / "processed"
)

OUTPUT_DIR = (
    BASE_DIR / "ai_module" / "outputs" / "rope" / "hold_stability"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# =====================================================
# 2. ANALYSIS SETTINGS
# =====================================================

LOW_MOVEMENT_PERCENTILE = 25

# Exploratory minimum duration, not an official
# Mallakhamb judging requirement.
MIN_CANDIDATE_DURATION_SECONDS = 0.25

VISIBILITY_THRESHOLD = 0.5

VELOCITY_COLUMNS = [
    "left_elbow_angle_change_deg_per_sec",
    "right_elbow_angle_change_deg_per_sec",
    "left_knee_angle_change_deg_per_sec",
    "right_knee_angle_change_deg_per_sec"
]

VISIBILITY_COLUMNS = [
    "left_shoulder_visibility",
    "right_shoulder_visibility",
    "left_elbow_visibility",
    "right_elbow_visibility",
    "left_wrist_visibility",
    "right_wrist_visibility",
    "left_hip_visibility",
    "right_hip_visibility",
    "left_knee_visibility",
    "right_knee_visibility",
    "left_ankle_visibility",
    "right_ankle_visibility"
]


# =====================================================
# 3. LOAD VIDEO INVENTORY
# =====================================================

def load_inventory():

    inventory = pd.read_csv(INVENTORY_PATH)

    inventory = inventory[
        inventory["apparatus"].str.lower() == "rope"
    ]

    return inventory


# =====================================================
# 4. LOAD MOVEMENT DATA
# =====================================================

def load_movement_data(video_id):

    matching_folders = list(
        PROCESSED_DIR.glob(f"{video_id}_*")
    )

    if len(matching_folders) != 1:
        raise FileNotFoundError(
            f"Expected one processed folder for {video_id}, "
            f"found {len(matching_folders)}"
        )

    csv_path = (
        matching_folders[0] / "movement_features.csv"
    )

    if not csv_path.exists():
        raise FileNotFoundError(
            f"Movement features not found for {video_id}"
        )

    df = pd.read_csv(csv_path)

    return df


# =====================================================
# 5. CALCULATE ROBUST MOVEMENT SPEED
# =====================================================

def calculate_robust_speed(df):

    available_columns = [
        col for col in VELOCITY_COLUMNS
        if col in df.columns
    ]

    if len(available_columns) != 4:
        raise ValueError(
            "One or more required joint velocity columns "
            "are missing."
        )

    velocities = df[available_columns].apply(
        pd.to_numeric,
        errors="coerce"
    )

    # Median reduces the influence of extreme
    # values from individual joints.
    robust_speed = velocities.abs().median(
        axis=1,
        skipna=True
    )

    valid_joint_count = velocities.notna().sum(axis=1)

    # Require at least three of four joint measurements.
    robust_speed[valid_joint_count < 3] = np.nan

    return robust_speed, valid_joint_count


# =====================================================
# 6. CALCULATE LANDMARK VISIBILITY
# =====================================================

def calculate_visibility(df):

    available_columns = [
        col for col in VISIBILITY_COLUMNS
        if col in df.columns
    ]

    if not available_columns:
        return None, None

    visibility = df[available_columns].apply(
        pd.to_numeric,
        errors="coerce"
    )

    low_visibility_count = (
        visibility < VISIBILITY_THRESHOLD
    ).sum(axis=1)

    valid_visibility_count = visibility.notna().sum(
        axis=1
    )

    return low_visibility_count, valid_visibility_count


# =====================================================
# 7. IDENTIFY CANDIDATE STABLE PERIODS
# =====================================================

def find_candidate_periods(df):

    if "timestamp_seconds" not in df.columns:
        raise ValueError("Timestamp column is missing.")

    df = df.copy()

    df["timestamp_seconds"] = pd.to_numeric(
        df["timestamp_seconds"],
        errors="coerce"
    )

    df = df.sort_values(
        "timestamp_seconds"
    ).reset_index(drop=True)

    df["robust_joint_speed"], df[
        "valid_joint_measurements"
    ] = calculate_robust_speed(df)

    # Estimate the movement threshold from this video.
    valid_speeds = df["robust_joint_speed"].dropna()

    if valid_speeds.empty:
        raise ValueError(
            "No valid movement-speed measurements."
        )

    threshold = float(
        valid_speeds.quantile(
            LOW_MOVEMENT_PERCENTILE / 100
        )
    )

    # Candidate low-movement frames.
    candidate_mask = (
        df["robust_joint_speed"].notna()
        & (df["robust_joint_speed"] <= threshold)
    )

    # Find continuous groups of candidate frames.
    groups = candidate_mask.ne(
        candidate_mask.shift(fill_value=False)
    ).cumsum()

    low_visibility, valid_visibility = (
        calculate_visibility(df)
    )

    if low_visibility is not None:
        df["low_visibility_count"] = low_visibility
        df["valid_visibility_count"] = valid_visibility

    # Estimate frame interval from timestamps.
    time_differences = (
        df["timestamp_seconds"].diff().dropna()
    )

    positive_differences = time_differences[
        time_differences > 0
    ]

    if positive_differences.empty:
        frame_interval = None
    else:
        frame_interval = float(
            positive_differences.median()
        )

    periods = []

    for group_id in groups[candidate_mask].unique():

        group = df[
            (groups == group_id) & candidate_mask
        ]

        if group.empty:
            continue

        start_time = float(
            group["timestamp_seconds"].iloc[0]
        )

        end_time = float(
            group["timestamp_seconds"].iloc[-1]
        )

        duration = (
            end_time - start_time + frame_interval
            if frame_interval is not None
            else 0
        )

        if duration < MIN_CANDIDATE_DURATION_SECONDS:
            continue

        period = {

            "start_seconds": round(start_time, 3),

            "end_seconds": round(end_time, 3),

            "duration_seconds": round(duration, 3),

            "frame_count": int(len(group)),

            "median_joint_speed_deg_per_sec": round(
                float(group["robust_joint_speed"].median()),
                3
            ),

            "average_joint_speed_deg_per_sec": round(
                float(group["robust_joint_speed"].mean()),
                3
            ),

            "measurement_quality": {}

        }

        # Report visibility separately.
        if "low_visibility_count" in group.columns:

            period["measurement_quality"] = {

                "average_low_visibility_landmarks": round(
                    float(
                        group["low_visibility_count"].mean()
                    ),
                    2
                ),

                "average_valid_visibility_landmarks": round(
                    float(
                        group["valid_visibility_count"].mean()
                    ),
                    2
                ),

                "visibility_threshold": VISIBILITY_THRESHOLD

            }

        periods.append(period)

    return threshold, periods, df


# =====================================================
# 8. BUILD VIDEO REPORT
# =====================================================

def build_report(video_row):

    video_id = video_row["video_id"]

    print(f"\nAnalysing {video_id}...")

    df = load_movement_data(video_id)

    threshold, periods, analysed_df = (
        find_candidate_periods(df)
    )

    report = {

        "video_id": video_id,

        "apparatus": "Rope",

        "action": video_row["action"],

        "total_frames": int(len(analysed_df)),

        "low_movement_percentile": (
            LOW_MOVEMENT_PERCENTILE
        ),

        "robust_speed_threshold_deg_per_sec": round(
            threshold,
            3
        ),

        "minimum_candidate_duration_seconds": (
            MIN_CANDIDATE_DURATION_SECONDS
        ),

        "candidate_period_count": len(periods),

        "candidate_periods": periods,

        "interpretation": (
            "These are exploratory low-movement periods "
            "identified using robust joint angular velocity. "
            "They do not establish that an official Mallakhamb "
            "hold was performed correctly. Visibility and "
            "measurement limitations must be considered. "
            "Final evaluation remains with human judges."
        )

    }

    output_path = (
        OUTPUT_DIR /
        f"{video_id}_hold_stability.json"
    )

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4
        )

    print(
        f"Candidate periods: {len(periods)}"
    )

    print(
        f"Report saved: {output_path}"
    )

    return report


# =====================================================
# 9. MAIN EXECUTION
# =====================================================

def main():

    print("\nMALLAKHAMB HOLD AND STABILITY ANALYSIS")
    print("=" * 55)

    inventory = load_inventory()

    print(
        f"Active rope videos: {len(inventory)}"
    )

    successful = 0
    failed = 0

    for _, video_row in inventory.iterrows():

        try:

            build_report(video_row)

            successful += 1

        except Exception as error:

            failed += 1

            print(
                f"ERROR processing {video_row['video_id']}: "
                f"{error}"
            )

    print("\n" + "=" * 55)

    print("ANALYSIS COMPLETED")

    print(f"Successful videos: {successful}")

    print(f"Failed videos: {failed}")

    print(f"Output folder: {OUTPUT_DIR}")


if __name__ == "__main__":

    main()
