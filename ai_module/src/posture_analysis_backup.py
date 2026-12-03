
import cv2
import pandas as pd
import math
from pathlib import Path

# ==========================================
# PROJECT PATHS
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

CSV_PATH = (
    PROJECT_ROOT / "ai_module" / "outputs" /
    "rope" / "pose_landmarks.csv"
)

VIDEO_PATH = (
    PROJECT_ROOT / "ai_module" / "data" /
    "rope" / "rope_test_01.mp4"
)

OUTPUT_PATH = (
    PROJECT_ROOT / "ai_module" / "outputs" /
    "rope" / "posture_analysis.csv"
)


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

    dot_product = ax * bx + ay * by

    magnitude_a = math.sqrt(ax**2 + ay**2)
    magnitude_b = math.sqrt(bx**2 + by**2)

    if magnitude_a == 0 or magnitude_b == 0:
        return None

    cosine = dot_product / (magnitude_a * magnitude_b)

    cosine = max(-1, min(1, cosine))

    angle = math.degrees(math.acos(cosine))

    return round(angle, 2)


# ==========================================
# GET LANDMARK PIXEL COORDINATES
# ==========================================

def get_point(landmarks, landmark_name, width, height):

    if landmark_name not in landmarks.index:
        return None

    landmark = landmarks.loc[landmark_name]

    # Check landmark visibility
    visibility = landmark["visibility"]

    if pd.isna(visibility) or visibility < 0.5:
        return None

    # Check coordinates
    x = landmark["x"]
    y = landmark["y"]

    if pd.isna(x) or pd.isna(y):
        return None

    # Convert normalized coordinates into pixels
    x = float(x) * width
    y = float(y) * height

    return (x, y)


# ==========================================
# CALCULATE SHOULDER AND HIP ALIGNMENT
# ==========================================

def calculate_alignment(left_point, right_point):

    if left_point is None or right_point is None:
        return None

    dx = right_point[0] - left_point[0]
    dy = right_point[1] - left_point[1]

    angle = math.degrees(math.atan2(dy, dx))

    # Normalize angle between -90 and +90 degrees
    angle = (angle + 90) % 180 - 90

    return round(angle, 2)


# ==========================================
# MAIN POSTURE ANALYSIS
# ==========================================

def main():

    print("Starting Body Posture Analysis...")

    # Check landmark CSV file
    if not CSV_PATH.exists():
        print("ERROR: Landmark CSV file not found!")
        return

    # Read landmark coordinates
    df = pd.read_csv(CSV_PATH)

    # Check original video
    video = cv2.VideoCapture(str(VIDEO_PATH))

    if not video.isOpened():
        print("ERROR: Original video not found!")
        return

    # Get video dimensions
    width = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))

    video.release()

    print(f"Video dimensions: {width} x {height}")

    results = []

    # Process each video frame
    for frame_number, frame_data in df.groupby("frame"):

        landmarks = frame_data.set_index("landmark_name")

        # Extract shoulder points
        left_shoulder = get_point(
            landmarks, "LEFT_SHOULDER", width, height
        )

        right_shoulder = get_point(
            landmarks, "RIGHT_SHOULDER", width, height
        )

        # Extract elbow points
        left_elbow = get_point(
            landmarks, "LEFT_ELBOW", width, height
        )

        right_elbow = get_point(
            landmarks, "RIGHT_ELBOW", width, height
        )

        # Extract wrist points
        left_wrist = get_point(
            landmarks, "LEFT_WRIST", width, height
        )

        right_wrist = get_point(
            landmarks, "RIGHT_WRIST", width, height
        )

        # Extract hip points
        left_hip = get_point(
            landmarks, "LEFT_HIP", width, height
        )

        right_hip = get_point(
            landmarks, "RIGHT_HIP", width, height
        )

        # Extract knee points
        left_knee = get_point(
            landmarks, "LEFT_KNEE", width, height
        )

        right_knee = get_point(
            landmarks, "RIGHT_KNEE", width, height
        )

        # Extract ankle points
        left_ankle = get_point(
            landmarks, "LEFT_ANKLE", width, height
        )

        right_ankle = get_point(
            landmarks, "RIGHT_ANKLE", width, height
        )

        # ==================================
        # JOINT ANGLE CALCULATIONS
        # ==================================

        left_elbow_angle = calculate_angle(
            left_shoulder, left_elbow, left_wrist
        )

        right_elbow_angle = calculate_angle(
            right_shoulder, right_elbow, right_wrist
        )

        left_knee_angle = calculate_angle(
            left_hip, left_knee, left_ankle
        )

        right_knee_angle = calculate_angle(
            right_hip, right_knee, right_ankle
        )

        # ==================================
        # BODY ALIGNMENT CALCULATIONS
        # ==================================

        shoulder_alignment = calculate_alignment(
            left_shoulder, right_shoulder
        )

        hip_alignment = calculate_alignment(
            left_hip, right_hip
        )

        # ==================================
        # TORSO LEAN CALCULATION
        # ==================================

        if all(p is not None for p in [
            left_shoulder,
            right_shoulder,
            left_hip,
            right_hip
        ]):

            shoulder_mid_x = (
                left_shoulder[0] + right_shoulder[0]
            ) / 2

            shoulder_mid_y = (
                left_shoulder[1] + right_shoulder[1]
            ) / 2

            hip_mid_x = (
                left_hip[0] + right_hip[0]
            ) / 2

            hip_mid_y = (
                left_hip[1] + right_hip[1]
            ) / 2

            torso_lean = math.degrees(
                math.atan2(
                    hip_mid_x - shoulder_mid_x,
                    hip_mid_y - shoulder_mid_y
                )
            )

            torso_lean = round(torso_lean, 2)

        else:
            torso_lean = None

        # ==================================
        # STORE FRAME RESULTS
        # ==================================

        results.append({
            "frame": frame_number,
            "left_elbow_angle": left_elbow_angle,
            "right_elbow_angle": right_elbow_angle,
            "left_knee_angle": left_knee_angle,
            "right_knee_angle": right_knee_angle,
            "shoulder_alignment": shoulder_alignment,
            "hip_alignment": hip_alignment,
            "torso_lean": torso_lean
        })

    # ==========================================
    # CREATE POSTURE DATAFRAME
    # ==========================================

    output_df = pd.DataFrame(results)

    # ==========================================
    # SMOOTH POSTURE MEASUREMENTS
    # ==========================================

    measurement_columns = [
        "left_elbow_angle",
        "right_elbow_angle",
        "left_knee_angle",
        "right_knee_angle",
        "shoulder_alignment",
        "hip_alignment",
        "torso_lean"
    ]

    for column in measurement_columns:

        output_df[column + "_smoothed"] = (
            output_df[column]
            .rolling(
                window=5,
                center=True,
                min_periods=1
            )
            .median()
        )

    # ==========================================
    # SAVE POSTURE ANALYSIS RESULTS
    # ==========================================

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    output_df.to_csv(
        OUTPUT_PATH,
        index=False
    )

    print("\nPosture Analysis Completed!")

    print("Total analysed frames:", len(output_df))

    print("Output saved at:", OUTPUT_PATH)

    print("\nFirst 5 analysis results:")

    print(output_df.head())


# ==========================================
# PROGRAM EXECUTION
# ==========================================

if __name__ == "__main__":
    main()
