
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

CSV_PATH = (
    PROJECT_ROOT
    / "ai_module"
    / "outputs"
    / "rope"
    / "processed"
)

# Inspect M03 first
file_path = next(CSV_PATH.glob("M03_*/movement_features.csv"))

df = pd.read_csv(file_path)

columns = [
    "frame",
    "timestamp_seconds",
    "left_elbow_angle_change_deg_per_sec",
    "right_elbow_angle_change_deg_per_sec",
    "left_knee_angle_change_deg_per_sec",
    "right_knee_angle_change_deg_per_sec",
    "mean_joint_movement_speed",
    "torso_lean_smoothed",
    "posture_variability_1sec"
]

print("\nTOP 10 JOINT MOVEMENT SPEED VALUES")
print(
    df.nlargest(10, "mean_joint_movement_speed")[columns]
    .to_string(index=False)
)

print("\nTOP 10 POSTURE VARIABILITY VALUES")
print(
    df.nlargest(10, "posture_variability_1sec")[columns]
    .to_string(index=False)
)

print("\nMISSING MEASUREMENTS")
print(df[columns].isna().sum())

print("\nDETAILED ANGLE INSPECTION")

columns_to_check = [
    "frame",
    "timestamp_seconds",
    "left_elbow_angle",
    "left_elbow_angle_smoothed",
    "left_elbow_visibility",
    "right_elbow_angle",
    "right_elbow_angle_smoothed",
    "right_elbow_visibility",
    "left_knee_angle",
    "left_knee_angle_smoothed",
    "right_knee_angle",
    "right_knee_angle_smoothed",
    "left_elbow_angle_change_deg_per_sec",
    "left_knee_angle_change_deg_per_sec",
    "right_knee_angle_change_deg_per_sec"
]

for start, end in [(44, 52), (68, 73), (80, 85)]:
    print(f"\nFrames {start} to {end}")
    print(
        df.loc[
            df["frame"].between(start, end),
            columns_to_check
        ].to_string(index=False)
    )

print("\nRAW LANDMARK COORDINATES")

video_folder = file_path.parent
pose_file = video_folder / "pose_landmarks.csv"

pose_df = pd.read_csv(pose_file)

important_landmarks = [
    "LEFT_SHOULDER",
    "LEFT_ELBOW",
    "LEFT_WRIST",
    "RIGHT_HIP",
    "RIGHT_KNEE",
    "RIGHT_ANKLE"
]

for start, end in [(44, 52), (68, 73), (80, 85)]:
    print(f"\nFrames {start} to {end}")

    selected = pose_df[
        pose_df["frame"].between(start, end)
        & pose_df["landmark_name"].isin(important_landmarks)
    ]

    print(
        selected[
            ["frame", "landmark_name", "x", "y", "visibility"]
        ].to_string(index=False)
    )
