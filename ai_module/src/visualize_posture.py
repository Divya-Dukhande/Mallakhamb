import traceback
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

# ==========================================
# PROJECT PATHS
# ==========================================

PROJECT_DIR = Path(__file__).resolve().parents[1]

PROCESSED_DIR = PROJECT_DIR / "outputs" / "rope" / "processed"

GRAPH_DIR = PROJECT_DIR / "outputs" / "rope" / "graphs"


# ==========================================
# VISUALIZE ONE VIDEO
# ==========================================

def visualize_video(csv_path, video_id):

    print(f"\nGenerating graphs for {video_id}...")

    df = pd.read_csv(csv_path)

    # Create separate folder for each video
    video_graph_dir = GRAPH_DIR / video_id
    video_graph_dir.mkdir(parents=True, exist_ok=True)

    # ======================================
    # GRAPH 1: ELBOW ANGLES
    # ======================================

    plt.figure(figsize=(12, 5))

    plt.plot(df["frame"], df["left_elbow_angle"],
             label="Left Elbow - Original", alpha=0.35)

    plt.plot(df["frame"], df["left_elbow_angle_smoothed"],
             label="Left Elbow - Smoothed", linewidth=2)

    plt.plot(df["frame"], df["right_elbow_angle"],
             label="Right Elbow - Original", alpha=0.35)

    plt.plot(df["frame"], df["right_elbow_angle_smoothed"],
             label="Right Elbow - Smoothed", linewidth=2)

    plt.title(f"{video_id} - Elbow Angle Analysis")
    plt.xlabel("Video Frame")
    plt.ylabel("Angle (Degrees)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()

    plt.savefig(video_graph_dir / "elbow_angles.png")
    plt.close()

    # ======================================
    # GRAPH 2: KNEE ANGLES
    # ======================================

    plt.figure(figsize=(12, 5))

    plt.plot(df["frame"], df["left_knee_angle"],
             label="Left Knee - Original", alpha=0.35)

    plt.plot(df["frame"], df["left_knee_angle_smoothed"],
             label="Left Knee - Smoothed", linewidth=2)

    plt.plot(df["frame"], df["right_knee_angle"],
             label="Right Knee - Original", alpha=0.35)

    plt.plot(df["frame"], df["right_knee_angle_smoothed"],
             label="Right Knee - Smoothed", linewidth=2)

    plt.title(f"{video_id} - Knee Angle Analysis")
    plt.xlabel("Video Frame")
    plt.ylabel("Angle (Degrees)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()

    plt.savefig(video_graph_dir / "knee_angles.png")
    plt.close()

    # ======================================
    # GRAPH 3: SHOULDER AND HIP ALIGNMENT
    # ======================================

    plt.figure(figsize=(12, 5))

    plt.plot(df["frame"], df["shoulder_alignment"],
             label="Shoulder - Original", alpha=0.35)

    plt.plot(df["frame"], df["shoulder_alignment_smoothed"],
             label="Shoulder - Smoothed", linewidth=2)

    plt.plot(df["frame"], df["hip_alignment"],
             label="Hip - Original", alpha=0.35)

    plt.plot(df["frame"], df["hip_alignment_smoothed"],
             label="Hip - Smoothed", linewidth=2)

    plt.axhline(y=0, linestyle="--", label="Reference Line")

    plt.title(f"{video_id} - Shoulder and Hip Alignment")
    plt.xlabel("Video Frame")
    plt.ylabel("Alignment Angle (Degrees)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()

    plt.savefig(video_graph_dir / "body_alignment.png")
    plt.close()

    # ======================================
    # GRAPH 4: TORSO LEAN
    # ======================================

    plt.figure(figsize=(12, 5))

    plt.plot(df["frame"], df["torso_lean"],
             label="Torso Lean - Original", alpha=0.35)

    plt.plot(df["frame"], df["torso_lean_smoothed"],
             label="Torso Lean - Smoothed", linewidth=2)

    plt.title(f"{video_id} - Torso Lean Analysis")
    plt.xlabel("Video Frame")
    plt.ylabel("Angle (Degrees)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()

    plt.savefig(video_graph_dir / "torso_lean.png")
    plt.close()

    print("Four graphs saved:", video_graph_dir)


# ==========================================
# MAIN FUNCTION
# ==========================================

def main():

    print("\nMALLAKHAMB ROPE - POSTURE VISUALIZATION")
    print("=" * 55)

    if not PROCESSED_DIR.exists():
        print("ERROR: Processed directory not found!")
        return

    GRAPH_DIR.mkdir(parents=True, exist_ok=True)

    csv_files = sorted(PROCESSED_DIR.glob("*/posture_analysis.csv"))

    if not csv_files:
        print("ERROR: No posture analysis CSV files found!")
        return

    successful = 0
    failed = 0

    for csv_path in csv_files:

        # Folder name starts with the video ID
        video_id = csv_path.parent.name.split("_", 1)[0]

        try:
            visualize_video(csv_path, video_id)
            successful += 1

        except Exception as error:
            print(f"ERROR processing {video_id}: {error}")
            traceback.print_exc()
            failed += 1

    print("\n" + "=" * 55)
    print("VISUALIZATION SUMMARY")
    print("=" * 55)
    print("Videos found:", len(csv_files))
    print("Successfully visualized:", successful)
    print("Failed:", failed)
    print("Expected graphs:", successful * 4)
    print("Graph location:", GRAPH_DIR)


# ==========================================
# PROGRAM EXECUTION
# ==========================================

if __name__ == "__main__":
    main()
