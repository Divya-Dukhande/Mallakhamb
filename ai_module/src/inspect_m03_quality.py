
import pandas as pd
import numpy as np
import cv2
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

FOLDER = (
    PROJECT_ROOT
    / "ai_module"
    / "outputs"
    / "rope"
    / "processed"
    / "M03_jump_and_catch"
)

VIDEO_PATH = (
    PROJECT_ROOT
    / "ai_module"
    / "data"
    / "rope"
    / "jump_and_catch.mp4"
)

# Read actual video dimensions
# Original M03 video dimensions
width = 1080
height = 1920

print(f"Video dimensions: {width} x {height}")

landmarks = pd.read_csv(FOLDER / "pose_landmarks.csv")
posture = pd.read_csv(FOLDER / "posture_analysis.csv")
movement = pd.read_csv(FOLDER / "movement_features.csv")

check = posture[
    [
        "frame",
        "left_elbow_angle",
        "left_elbow_angle_smoothed",
        "left_elbow_visibility"
    ]
].merge(
    movement[
        [
            "frame",
            "timestamp_seconds",
            "left_elbow_angle_change_deg_per_sec",
            "mean_joint_movement_speed"
        ]
    ],
    on="frame"
)

check = check.sort_values("frame")

check["frame_gap"] = check["frame"].diff()

print("\nM03 LEFT ELBOW MOVEMENT CHECK")
print("=" * 90)

print(
    check[
        (check["frame"] >= 44) &
        (check["frame"] <= 52)
    ].to_string(index=False)
)
print("\nINDEPENDENT LEFT ELBOW ANGLE VERIFICATION")
print("=" * 75)

for frame in range(44, 53):

    data = landmarks[landmarks["frame"] == frame]

    points = {}

    for name in ["LEFT_SHOULDER", "LEFT_ELBOW", "LEFT_WRIST"]:

        row = data[data["landmark_name"] == name].iloc[0]

        points[name] = np.array([
            row["x"] * width,
            row["y"] * height
        ])

    a = points["LEFT_SHOULDER"] - points["LEFT_ELBOW"]
    b = points["LEFT_WRIST"] - points["LEFT_ELBOW"]

    cosine = np.dot(a, b) / (
        np.linalg.norm(a) * np.linalg.norm(b)
    )

    cosine = np.clip(cosine, -1, 1)

    calculated_angle = np.degrees(np.arccos(cosine))

    saved_angle = posture.loc[
        posture["frame"] == frame,
        "left_elbow_angle"
    ].iloc[0]

    print(
        f"Frame {frame}: "
        f"Saved={saved_angle:.2f} | "
        f"Independent={calculated_angle:.2f}"
    )

print("\nVERIFICATION COMPLETED!")
