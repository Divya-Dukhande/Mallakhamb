
import cv2
import mediapipe as mp
import csv
from pathlib import Path

# Project paths
PROJECT_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_DIR / "data" / "rope"
INVENTORY_PATH = DATA_DIR / "video_inventory.csv"

MODEL_PATH = PROJECT_DIR / "models" / "pose_landmarker_full.task"

OUTPUT_DIR = PROJECT_DIR / "outputs" / "rope" / "processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def get_pose_center(pose):
    """Find approximate body centre using hip landmarks."""

    left_hip = pose[23]
    right_hip = pose[24]

    if left_hip.visibility < 0.5 or right_hip.visibility < 0.5:
        return None

    center_x = (left_hip.x + right_hip.x) / 2
    center_y = (left_hip.y + right_hip.y) / 2

    return (center_x, center_y)


def select_performer(poses, previous_center):
    """Select the central performer and follow position continuity."""

    candidates = []

    for pose in poses:
        center = get_pose_center(pose)

        if center is not None:
            candidates.append((pose, center))

    if not candidates:
        return None, previous_center

    # First frame: choose person closest to video centre
    if previous_center is None:

        selected_pose, selected_center = min(
            candidates,
            key=lambda item: (
                (item[1][0] - 0.5) ** 2 +
                (item[1][1] - 0.5) ** 2
            )
        )

        return selected_pose, selected_center

    # Following frames: choose person closest to previous position
    selected_pose, selected_center = min(
        candidates,
        key=lambda item: (
            (item[1][0] - previous_center[0]) ** 2 +
            (item[1][1] - previous_center[1]) ** 2
        )
    )

    distance = (
        (selected_center[0] - previous_center[0]) ** 2 +
        (selected_center[1] - previous_center[1]) ** 2
    ) ** 0.5

    # Avoid switching to a person too far from previous position
    if distance > 0.35:
        return None, previous_center

    return selected_pose, selected_center


def process_video(video_id, video_path, action):

    print("\n" + "=" * 55)
    print(f"Processing: {video_path.name}")
    print("=" * 55)

    # Create separate output folder for each video
    video_output_dir = OUTPUT_DIR / f"{video_id}_{video_path.stem}"
    video_output_dir.mkdir(parents=True, exist_ok=True)

    output_video = video_output_dir / "pose_detected.mp4"
    output_csv = video_output_dir / "pose_landmarks.csv"

    # Open input video
    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        print(f"ERROR: Cannot open video: {video_path}")
        return False

    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    if fps <= 0 or width <= 0 or height <= 0:
        cap.release()
        print("ERROR: Invalid video properties.")
        return False

    # Create output video
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")

    writer = cv2.VideoWriter(
        str(output_video),
        fourcc,
        fps,
        (width, height)
    )

    if not writer.isOpened():
        cap.release()
        print("ERROR: Could not create output video.")
        return False

    # MediaPipe setup
    BaseOptions = mp.tasks.BaseOptions
    PoseLandmarker = mp.tasks.vision.PoseLandmarker
    PoseLandmarkerOptions = mp.tasks.vision.PoseLandmarkerOptions
    RunningMode = mp.tasks.vision.RunningMode

    options = PoseLandmarkerOptions(
        base_options=BaseOptions(
            model_asset_path=str(MODEL_PATH)
        ),
        running_mode=RunningMode.VIDEO,
        num_poses=5
    )

    connections = (
        mp.tasks.vision.PoseLandmarksConnections.POSE_LANDMARKS
    )

    landmark_names = [
        landmark.name
        for landmark in mp.tasks.vision.PoseLandmark
    ]

    frame_count = 0
    detected_frames = 0
    previous_center = None

    try:

        with open(output_csv, "w", newline="", encoding="utf-8") as csv_file:

            fieldnames = [
                "frame",
                "timestamp_ms",
                "landmark_index",
                "landmark_name",
                "x",
                "y",
                "z",
                "visibility",
                "presence"
            ]

            csv_writer = csv.DictWriter(
                csv_file,
                fieldnames=fieldnames
            )

            csv_writer.writeheader()

            with PoseLandmarker.create_from_options(options) as landmarker:

                while True:

                    success, frame = cap.read()

                    if not success:
                        break

                    timestamp_ms = int((frame_count / fps) * 1000)

                    rgb_frame = cv2.cvtColor(
                        frame,
                        cv2.COLOR_BGR2RGB
                    )

                    mp_image = mp.Image(
                        image_format=mp.ImageFormat.SRGB,
                        data=rgb_frame
                    )

                    result = landmarker.detect_for_video(
                        mp_image,
                        timestamp_ms
                    )

                    # Select and track the Mallakhamb performer
                    selected_pose, previous_center = select_performer(
                        result.pose_landmarks,
                        previous_center
                    )

                    if selected_pose is not None:

                        detected_frames += 1

                        # Save selected performer's 33 landmarks
                        for index, landmark in enumerate(selected_pose):

                            csv_writer.writerow({
                                "frame": frame_count,
                                "timestamp_ms": timestamp_ms,
                                "landmark_index": index,
                                "landmark_name": landmark_names[index],
                                "x": landmark.x,
                                "y": landmark.y,
                                "z": landmark.z,
                                "visibility": landmark.visibility,
                                "presence": landmark.presence
                            })

                        # Draw body skeleton
                        for connection in connections:

                            start = selected_pose[connection.start]
                            end = selected_pose[connection.end]

                            start_point = (
                                int(start.x * width),
                                int(start.y * height)
                            )

                            end_point = (
                                int(end.x * width),
                                int(end.y * height)
                            )

                            cv2.line(
                                frame,
                                start_point,
                                end_point,
                                (0, 255, 0),
                                2
                            )

                        # Draw body landmarks
                        for landmark in selected_pose:

                            point = (
                                int(landmark.x * width),
                                int(landmark.y * height)
                            )

                            cv2.circle(
                                frame,
                                point,
                                4,
                                (0, 0, 255),
                                -1
                            )

                    writer.write(frame)
                    frame_count += 1

    except Exception as error:

        print(f"ERROR while processing {video_path.name}: {error}")
        return False

    finally:
        cap.release()
        writer.release()

    # Display processing summary
    print("\nProcessing completed!")
    print(f"Action: {action}")
    print(f"Total frames: {frame_count}")
    print(f"Detected frames: {detected_frames}")

    if frame_count > 0:

        detection_rate = detected_frames / frame_count * 100

        print(f"Pose detection frame rate: {detection_rate:.2f}%")

    print(f"Output video: {output_video}")
    print(f"Landmark CSV: {output_csv}")

    return True


def main():

    print("\nMALLAKHAMB ROPE - BATCH POSE DETECTION")
    print("=" * 55)

    if not INVENTORY_PATH.exists():
        raise FileNotFoundError(
            f"Video inventory not found: {INVENTORY_PATH}"
        )

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Pose model not found: {MODEL_PATH}"
        )

    # Read video inventory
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
            print(f"Skipping invalid action: {filename}")
            failed += 1
            continue

        video_path = DATA_DIR / f"{action}s" / filename

        if not video_path.exists():
            print(f"Video not found: {video_path}")
            failed += 1
            continue

        result = process_video(
            video_id,
            video_path,
            action
        )

        if result:
            successful += 1
        else:
            failed += 1

    print("\n" + "=" * 55)
    print("BATCH PROCESSING SUMMARY")
    print("=" * 55)
    print(f"Total videos in inventory: {len(videos)}")
    print(f"Successfully processed: {successful}")
    print(f"Failed videos: {failed}")
    print(f"Results saved in: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
