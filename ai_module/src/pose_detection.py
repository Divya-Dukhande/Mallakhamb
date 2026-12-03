
import csv
from pathlib import Path
from typing import Any

import cv2
import mediapipe as mp

# Project paths
PROJECT_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_DIR / "data" / "rope"
INVENTORY_PATH = DATA_DIR / "video_inventory.csv"

MODEL_PATH = PROJECT_DIR / "models" / "pose_landmarker_full.task"

OUTPUT_DIR = PROJECT_DIR / "outputs" / "rope" / "processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def get_pose_center(pose) -> tuple[float, float] | None:
    """
    Find approximate body centre using visible hip landmarks, falling back
    to visible torso/shoulder landmarks if one hip is briefly occluded.
    """
    left_hip, right_hip = pose[23], pose[24]
    if left_hip.visibility >= 0.45 and right_hip.visibility >= 0.45:
        return ((left_hip.x + right_hip.x) / 2.0, (left_hip.y + right_hip.y) / 2.0)

    torso_indices = (11, 12, 23, 24)
    visible = [pose[i] for i in torso_indices if pose[i].visibility >= 0.45]
    if len(visible) >= 2:
        cx = sum(lm.x for lm in visible) / len(visible)
        cy = sum(lm.y for lm in visible) / len(visible)
        return (cx, cy)

    return None


def _pose_span(pose) -> float:
    """Normalized vertical/diagonal body span to favor foreground athlete over distant spectators."""
    visible = [lm for lm in pose if lm.visibility >= 0.45]
    if len(visible) < 4:
        return 0.0
    xs = [lm.x for lm in visible]
    ys = [lm.y for lm in visible]
    return max(max(xs) - min(xs), max(ys) - min(ys))


def select_performer(
    poses,
    previous_center: tuple[float, float] | None,
    missed_frames: int = 0,
):
    """Select the primary Mallakhamb performer and maintain tracking continuity."""
    candidates = []
    for pose in poses or []:
        center = get_pose_center(pose)
        if center is not None:
            candidates.append((pose, center, _pose_span(pose)))

    if not candidates:
        return None, previous_center

    # Initial frame: prefer prominent, near-central athlete
    if previous_center is None:
        selected_pose, selected_center, _ = min(
            candidates,
            key=lambda item: (
                abs(item[1][0] - 0.5)
                + 0.15 * abs(item[1][1] - 0.5)
                - 0.35 * item[2]
            ),
        )
        return selected_pose, selected_center

    # Subsequent frames: follow spatial continuity cleanly (works for portrait & landscape)
    selected_pose, selected_center, _ = min(
        candidates,
        key=lambda item: (
            (item[1][0] - previous_center[0]) ** 2
            + (item[1][1] - previous_center[1]) ** 2
        ),
    )

    distance = (
        (selected_center[0] - previous_center[0]) ** 2
        + (selected_center[1] - previous_center[1]) ** 2
    ) ** 0.5

    max_jump = 0.35 + 0.05 * min(max(missed_frames, 0), 5)
    if distance > max_jump:
        return None, previous_center

    return selected_pose, selected_center


def _has_edge_clipping(pose, margin: float = 0.02) -> bool:
    """Detect whether visible key landmarks touch or cross the camera frame edges."""
    key_indices = (0, 11, 12, 15, 16, 23, 24, 27, 28)
    for idx in key_indices:
        lm = pose[idx]
        if lm.visibility >= 0.45:
            if lm.x < margin or lm.x > (1.0 - margin) or lm.y < margin or lm.y > (1.0 - margin):
                return True
    return False


def detect_pose_for_video(
    video_path: Path,
    landmarks_csv: Path,
    annotated_video_path: Path | None = None,
    model_path: Path = MODEL_PATH,
) -> dict[str, Any]:
    """
    Run MediaPipe PoseLandmarker (Tasks API) on `video_path`.
    Writes `landmarks_csv` and optionally `annotated_video_path`.
    Returns rich video and pose-detection telemetry.
    """
    if not model_path.exists():
        raise FileNotFoundError(f"Pose model not found: {model_path}")

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError(f"Cannot open video: {video_path}")

    raw_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    fps = raw_fps if (0.0 < raw_fps <= 240.0) else 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    total_frames_prop = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

    if width <= 0 or height <= 0:
        cap.release()
        raise ValueError("Invalid video frame dimensions.")

    writer = None
    if annotated_video_path is not None:
        annotated_video_path.parent.mkdir(parents=True, exist_ok=True)
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(annotated_video_path), fourcc, fps, (width, height))
        if not writer.isOpened():
            writer = None

    landmarks_csv.parent.mkdir(parents=True, exist_ok=True)

    BaseOptions = mp.tasks.BaseOptions
    PoseLandmarker = mp.tasks.vision.PoseLandmarker
    PoseLandmarkerOptions = mp.tasks.vision.PoseLandmarkerOptions
    RunningMode = mp.tasks.vision.RunningMode

    options = PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(model_path)),
        running_mode=RunningMode.VIDEO,
        num_poses=5,
    )
    connections = mp.tasks.vision.PoseLandmarksConnections.POSE_LANDMARKS
    landmark_names = [landmark.name for landmark in mp.tasks.vision.PoseLandmark]

    frame_count = 0
    detected_frames = 0
    edge_clipped_frames = 0
    multi_person_frames = 0
    missed_streak = 0
    previous_center = None

    try:
        with open(landmarks_csv, "w", newline="", encoding="utf-8") as csv_file:
            fieldnames = [
                "frame",
                "timestamp_ms",
                "landmark_index",
                "landmark_name",
                "x",
                "y",
                "z",
                "visibility",
                "presence",
            ]
            csv_writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
            csv_writer.writeheader()

            with PoseLandmarker.create_from_options(options) as landmarker:
                while True:
                    success, frame = cap.read()
                    if not success:
                        break

                    timestamp_ms = int((frame_count / fps) * 1000)
                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
                    result = landmarker.detect_for_video(mp_image, timestamp_ms)

                    if result.pose_landmarks and len(result.pose_landmarks) > 1:
                        multi_person_frames += 1

                    selected_pose, previous_center = select_performer(
                        result.pose_landmarks,
                        previous_center,
                        missed_frames=missed_streak,
                    )

                    if selected_pose is not None:
                        detected_frames += 1
                        missed_streak = 0
                        if _has_edge_clipping(selected_pose):
                            edge_clipped_frames += 1

                        for index, landmark in enumerate(selected_pose):
                            csv_writer.writerow(
                                {
                                    "frame": frame_count,
                                    "timestamp_ms": timestamp_ms,
                                    "landmark_index": index,
                                    "landmark_name": landmark_names[index],
                                    "x": landmark.x,
                                    "y": landmark.y,
                                    "z": landmark.z,
                                    "visibility": landmark.visibility,
                                    "presence": landmark.presence,
                                }
                            )

                        if writer is not None:
                            for connection in connections:
                                start = selected_pose[connection.start]
                                end = selected_pose[connection.end]
                                cv2.line(
                                    frame,
                                    (int(start.x * width), int(start.y * height)),
                                    (int(end.x * width), int(end.y * height)),
                                    (0, 255, 0),
                                    2,
                                )
                            for landmark in selected_pose:
                                cv2.circle(
                                    frame,
                                    (int(landmark.x * width), int(landmark.y * height)),
                                    4,
                                    (0, 0, 255),
                                    -1,
                                )
                    else:
                        missed_streak += 1

                    if writer is not None:
                        writer.write(frame)

                    frame_count += 1
    finally:
        cap.release()
        if writer is not None:
            writer.release()

    total_frames = frame_count if frame_count > 0 else total_frames_prop
    return {
        "fps": round(fps, 3),
        "width": width,
        "height": height,
        "orientation": "portrait" if height > width else ("landscape" if width > height else "square"),
        "total_frames": total_frames,
        "detected_frames": detected_frames,
        "detection_coverage_ratio": round((detected_frames / total_frames), 4) if total_frames > 0 else 0.0,
        "edge_clipped_frames": edge_clipped_frames,
        "edge_clipped_ratio": round((edge_clipped_frames / detected_frames), 4) if detected_frames > 0 else 0.0,
        "multi_person_frames": multi_person_frames,
        "duration_seconds": round((total_frames / fps), 3) if fps > 0 else 0.0,
    }


def process_video(video_id, video_path, action, output_dir=OUTPUT_DIR):
    """Process one dataset video and write pose_detected.mp4 and pose_landmarks.csv."""
    print("\n" + "=" * 55)
    print(f"Processing: {video_path.name}")
    print("=" * 55)

    video_output_dir = Path(output_dir) / f"{video_id}_{video_path.stem}"
    video_output_dir.mkdir(parents=True, exist_ok=True)

    output_video = video_output_dir / "pose_detected.mp4"
    output_csv = video_output_dir / "pose_landmarks.csv"

    try:
        info = detect_pose_for_video(
            video_path=video_path,
            landmarks_csv=output_csv,
            annotated_video_path=output_video,
        )
    except Exception as error:
        print(f"ERROR while processing {video_path.name}: {error}")
        return False

    print("\nProcessing completed!")
    print(f"Action: {action}")
    print(f"Total frames: {info['total_frames']}")
    print(f"Detected frames: {info['detected_frames']}")
    print(f"Pose detection frame rate: {info['detection_coverage_ratio'] * 100:.2f}%")
    print(f"Output video: {output_video}")
    print(f"Landmark CSV: {output_csv}")
    return True


def main(output_dir=OUTPUT_DIR):

    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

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
            action,
            output_dir=target_dir,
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
    print(f"Results saved in: {target_dir}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Batch Rope Mallakhamb pose detection.")
    parser.add_argument(
        "--output-dir",
        default=str(OUTPUT_DIR),
        help="Target directory for pose_detected.mp4 and pose_landmarks.csv outputs.",
    )
    args = parser.parse_args()
    main(output_dir=args.output_dir)
