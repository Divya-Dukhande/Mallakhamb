import argparse
import json
import re
from pathlib import Path

import cv2
import pandas as pd

from judge_logic import build_judge_review


# =====================================================
# 1. PROJECT PATHS
# =====================================================

PROJECT_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_DIR / "data"
ROPE_DATA_DIR = DATA_DIR / "rope"
ROPE_OUTPUT_ROOT = PROJECT_DIR / "outputs" / "rope"
OUTPUT_DIR = ROPE_OUTPUT_ROOT / "processed"
RERUN_PROCESSED_DIR = OUTPUT_DIR / "pose_detection_rerun"
RERUN_ROOT = ROPE_OUTPUT_ROOT / "rerun_evaluation"
ASSESSMENT_DIR = RERUN_ROOT / "assessments"
HOLD_STABILITY_DIR = RERUN_ROOT / "hold_stability"
JUDGE_REPORTS_DIR = RERUN_ROOT / "judge_reports"
EVIDENCE_DIR = RERUN_ROOT / "evidence"
RESEARCH_DIR = RERUN_ROOT / "research_evaluation"

COP_FILE = DATA_DIR / "cop_reference.json"
INVENTORY_FILE = ROPE_DATA_DIR / "video_inventory.csv"


# =====================================================
# 2. NORMALIZE ELEMENT NAMES
# =====================================================

def normalize_element_name(name):

    name = str(name).lower()

    # Fix common text encoding issue
    name = name.replace("Â½", "½")

    # Ignore optional descriptions in brackets
    name = re.sub(r"\([^)]*\)", "", name)

    # Treat & and and as equivalent
    name = name.replace("&", "and")

    # Standardize spaces
    name = " ".join(name.split())

    return name.strip()


# =====================================================
# 3. VIDEO METADATA HELPER (RESEARCH BATCH MODE)
# =====================================================

def get_video_metadata(video):
    """Read video file metadata (FPS, frame count, duration) for research evaluation."""
    action = str(video["action"]).strip().lower()
    filename = str(video["filename"]).strip()
    video_path = ROPE_DATA_DIR / f"{action}s" / filename

    fps = 30.0
    total_frames = 0
    duration_seconds = 0.0

    if video_path.exists():
        cap = cv2.VideoCapture(str(video_path))
        if cap.isOpened():
            raw_fps = cap.get(cv2.CAP_PROP_FPS)
            raw_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            if raw_fps and raw_fps > 0:
                fps = float(raw_fps)
            if raw_frames and raw_frames > 0:
                total_frames = int(raw_frames)
                duration_seconds = total_frames / fps
        cap.release()

    return {
        "video_id": str(video["video_id"]).strip(),
        "apparatus": str(video.get("apparatus", "Rope")).strip(),
        "action": str(video["action"]).strip(),
        "filename": filename,
        "observed_movement": video.get("observed_movement", "Not specified"),
        "cop_candidate": video.get("cop_candidate", "Unverified"),
        "fps": fps,
        "total_frames": total_frames,
        "duration_seconds": duration_seconds,
    }


# =====================================================
# 4. ASSESS INDIVIDUAL VIDEO (RESEARCH BATCH MODE)
# =====================================================

def assess_video(video, rope_mounts, rope_dismounts):

    video_id = str(video["video_id"]).strip()
    action = str(video["action"]).strip().lower()

    # Prefer rerun pose detection outputs when present, without modifying originals
    video_folders = list(RERUN_PROCESSED_DIR.glob(f"{video_id}_*")) if RERUN_PROCESSED_DIR.exists() else []
    if not video_folders:
        video_folders = list(OUTPUT_DIR.glob(f"{video_id}_*"))

    if not video_folders:
        print(f"WARNING: Processed folder not found for {video_id}")
        return None

    video_folder = video_folders[0]
    landmarks_file = video_folder / "pose_landmarks.csv"
    if not landmarks_file.exists():
        print(f"WARNING: Landmark CSV missing for {video_id}")
        return None

    from hold_stability import determine_reliability, find_candidate_periods
    from movement_features import extract_movement_dataframe, get_video_fps
    from posture_analysis import analyze_posture_dataframe

    video_path = ROPE_DATA_DIR / f"{action}s" / str(video["filename"]).strip()
    cap = cv2.VideoCapture(str(video_path))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0) if cap.isOpened() else 1080
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0) if cap.isOpened() else 1920
    if cap.isOpened():
        cap.release()
    fps = get_video_fps(video_path) if video_path.exists() else 30.0

    landmarks_df = pd.read_csv(landmarks_file)
    posture_df = analyze_posture_dataframe(video_id, landmarks_df, w, h)
    movement_df = extract_movement_dataframe(posture_df, fps)

    try:
        threshold, periods, analysed_df = find_candidate_periods(movement_df)
        hold_report = {
            "robust_speed_threshold_deg_per_sec": round(threshold, 3),
            "candidate_period_count": len(periods),
            "candidate_periods": periods,
            "reliability": determine_reliability(periods, analysed_df),
        }
    except Exception:
        hold_report = {
            "candidate_period_count": 0,
            "candidate_periods": [],
            "reliability": {"status": "insufficient_data", "message": "Insufficient joint velocity data."},
        }

    # Save rerun intermediate posture/movement/hold outputs in RERUN_ROOT (not overwriting originals)
    RERUN_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    HOLD_STABILITY_DIR.mkdir(parents=True, exist_ok=True)
    if video_folder.parent == RERUN_PROCESSED_DIR:
        posture_df.to_csv(video_folder / "posture_analysis.csv", index=False)
        movement_df.to_csv(video_folder / "movement_features.csv", index=False)
    with open(HOLD_STABILITY_DIR / f"{video_id}_hold_stability.json", "w", encoding="utf-8") as hf:
        json.dump(hold_report, hf, indent=2, ensure_ascii=False)

    # Select official elements
    if action == "mount":
        elements = rope_mounts
    elif action == "dismount":
        elements = rope_dismounts
    else:
        print(f"WARNING: Unknown action for {video_id}")
        return None

    # Read candidate information
    candidate = str(video.get("cop_candidate", "Unverified")).strip()

    # Split multiple candidate elements
    candidate_parts = [
        part.strip()
        for part in candidate.split(";")
        if part.strip()
    ]

    matched_elements = []

    # Match each candidate separately
    for candidate_part in candidate_parts:

        matched = None

        if candidate_part.lower() != "unverified":

            matched = next(
                (
                    element for element in elements
                    if normalize_element_name(element["name"])
                    == normalize_element_name(candidate_part)
                ),
                None
            )

        matched_elements.append({
            "candidate": candidate_part,
            "matched": matched
        })

    return {
        "video_id": video_id,
        "action": action,
        "observed_movement": video.get(
            "observed_movement", "Not specified"
        ),
        "cop_candidate": candidate,
        "matched_elements": matched_elements,
        "posture_data": posture_df,
        "movement_data": movement_df,
        "landmarks_data": landmarks_df,
        "hold_report": hold_report,
    }


# =====================================================
# 5. DATA QUALITY ANALYSIS (TECHNICAL RESEARCH ONLY)
# =====================================================

def build_data_quality_report(posture_df):

    posture_columns = [
        "left_elbow_angle_smoothed",
        "right_elbow_angle_smoothed",
        "left_knee_angle_smoothed",
        "right_knee_angle_smoothed",
        "shoulder_alignment_smoothed",
        "hip_alignment_smoothed",
        "torso_lean_smoothed"
    ]

    available_columns = [
        column for column in posture_columns
        if column in posture_df.columns
    ]

    measurement_data = posture_df[
        available_columns
    ].apply(pd.to_numeric, errors="coerce")

    total_frames = len(posture_df)
    total_expected = total_frames * len(available_columns)
    missing_by_column = measurement_data.isna().sum().to_dict()
    total_missing = int(measurement_data.isna().sum().sum())
    missing_percentage = (
        round((total_missing / total_expected) * 100, 2)
        if total_expected > 0 else None
    )

    visibility_columns = [
        column for column in posture_df.columns
        if column.endswith("_visibility")
    ]

    visibility_data = posture_df[
        visibility_columns
    ].apply(pd.to_numeric, errors="coerce")

    visibility_threshold = 0.5
    low_visibility_by_column = (
        (visibility_data < visibility_threshold)
        .sum()
        .to_dict()
    )
    total_low_visibility = int(
        (visibility_data < visibility_threshold)
        .sum()
        .sum()
    )

    return {
        "total_frames": total_frames,
        "posture_measurements": {
            "expected_values": total_expected,
            "missing_values": total_missing,
            "missing_percentage": missing_percentage,
            "missing_by_column": {
                key: int(value)
                for key, value in missing_by_column.items()
            }
        },
        "landmark_visibility": {
            "visibility_threshold_used": visibility_threshold,
            "threshold_is_diagnostic_only": True,
            "low_visibility_by_column": {
                key: int(value)
                for key, value in low_visibility_by_column.items()
            },
            "total_low_visibility_values": total_low_visibility
        },
        "quality_flags": {
            "missing_posture_measurements": total_missing > 0,
            "low_landmark_visibility": total_low_visibility > 0
        },
        "interpretation": (
            "Data-quality indicators describe measurement "
            "availability and visibility. They do not determine "
            "whether a Mallakhamb element was performed correctly."
        )
    }


# =====================================================
# 6. BUILD TECHNICAL ASSESSMENT REPORT (RESEARCH ONLY)
# =====================================================

def build_assessment_report(result, video, research_metrics):

    posture_df = result["posture_data"]
    movement_df = result["movement_data"]

    measurements = {}
    posture_columns = [
        "left_elbow_angle_smoothed",
        "right_elbow_angle_smoothed",
        "left_knee_angle_smoothed",
        "right_knee_angle_smoothed",
        "shoulder_alignment_smoothed",
        "hip_alignment_smoothed",
        "torso_lean_smoothed"
    ]

    for column in posture_columns:
        if column in posture_df.columns:
            values = pd.to_numeric(
                posture_df[column], errors="coerce"
            ).dropna()
            if not values.empty:
                measurements[column] = {
                    "mean": round(float(values.mean()), 2),
                    "minimum": round(float(values.min()), 2),
                    "maximum": round(float(values.max()), 2)
                }

    visibility_columns = [
        column for column in posture_df.columns
        if column.endswith("_visibility")
    ]

    visibility = {}
    if visibility_columns:
        visibility_values = posture_df[
            visibility_columns
        ].apply(pd.to_numeric, errors="coerce")

        visibility["mean"] = (
            None
            if visibility_values.isna().all().all()
            else round(float(visibility_values.mean().mean()), 3)
        )
        visibility["missing_measurements"] = int(
            visibility_values.isna().sum().sum()
        )

    evidence = []
    if (
        "timestamp_seconds" in movement_df.columns
        and "frame" in movement_df.columns
    ):
        valid_data = movement_df.dropna(
            subset=["timestamp_seconds"]
        ).sort_values("timestamp_seconds")

        if not valid_data.empty:
            quantiles = valid_data[
                "timestamp_seconds"
            ].quantile([0, 0.25, 0.50, 0.75, 1.0])
            sample_indices = valid_data[
                "timestamp_seconds"
            ].searchsorted(quantiles)
            sampled = valid_data.iloc[sorted(set(sample_indices))]

            for _, row in sampled.iterrows():
                speed = None
                if (
                    "mean_joint_movement_speed" in movement_df.columns
                    and pd.notna(row["mean_joint_movement_speed"])
                ):
                    speed = round(float(row["mean_joint_movement_speed"]), 2)

                evidence.append({
                    "frame": int(row["frame"]),
                    "timestamp_seconds": round(float(row["timestamp_seconds"]), 2),
                    "mean_joint_movement_speed": speed
                })

    element_results = []
    for item in result["matched_elements"]:
        matched = item["matched"]
        element_results.append({
            "candidate": item["candidate"],
            "reference_match": matched is not None,
            "official_element": matched["name"] if matched else None,
            "difficulty_category": matched["category"] if matched else None,
            "cop_page": matched.get("cop_page") if matched else None
        })

    all_matched = (
        len(element_results) > 0
        and all(item["reference_match"] for item in element_results)
    )

    return {
        "video_id": result["video_id"],
        "apparatus": "Rope",
        "action": result["action"],
        "observed_movement": result["observed_movement"],
        "cop_assessment": {
            "candidate": result["cop_candidate"],
            "reference_match": all_matched,
            "elements": element_results,
            "label_status": video.get("label_status", "provisional")
        },
        "posture_measurements": measurements,
        "landmark_visibility": visibility,
        "data_quality": build_data_quality_report(posture_df),
        "hold_stability_summary": (
            {
                "candidate_period_count": result["hold_report"].get("candidate_period_count", 0),
                "candidate_periods": result["hold_report"].get("candidate_periods", []),
                "reliability": result["hold_report"].get("reliability"),
            }
            if result["hold_report"] else None
        ),
        "research_metrics": research_metrics,
        "timestamped_evidence": evidence,
        "limitations": [
            "Measurements are based on 2D video pose estimation.",
            "Camera angle and landmark visibility can affect measurements.",
            "Pose measurements alone cannot confirm element correctness.",
            "Code of Points reference matching does not verify execution.",
            "Official deductions are not assigned automatically."
        ],
        "judge_verification": {
            "status": "Pending",
            "final_decision": None,
            "comments": None
        }
    }


def run_research_evaluation():
    """Generate separate technical MCA research outputs from the research inventory."""
    print("Mallakhamb AI — Technical Research Evaluation (MCA Backend)")
    print("=" * 60)

    with open(COP_FILE, "r", encoding="utf-8") as file:
        cop_data = json.load(file)

    inventory = pd.read_csv(INVENTORY_FILE)
    rope_mounts = cop_data["apparatus"]["rope"]["mounts"]
    rope_dismounts = cop_data["apparatus"]["rope"]["dismounts"]

    ASSESSMENT_DIR.mkdir(parents=True, exist_ok=True)
    RESEARCH_DIR.mkdir(parents=True, exist_ok=True)

    successful_reports = 0
    research_rows = []

    for _, video in inventory.iterrows():
        video = video.to_dict()
        result = assess_video(video, rope_mounts, rope_dismounts)
        if result is None:
            continue

        element_results = [
            {
                "candidate": item["candidate"],
                "reference_match": item["matched"] is not None,
                "official_element": item["matched"]["name"] if item["matched"] else None,
                "difficulty_category": item["matched"]["category"] if item["matched"] else None,
                "cop_page": item["matched"].get("cop_page") if item["matched"] else None,
            }
            for item in result["matched_elements"]
        ]

        from evidence_exporter import export_evidence_frames
        from posture_analysis import assess_landmark_quality
        from report_schema import validate_report_contract

        video_path = ROPE_DATA_DIR / f"{result['action']}s" / video["filename"]
        cap = cv2.VideoCapture(str(video_path))
        if cap.isOpened():
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            cap.release()
        else:
            w, h = 0, 0

        video_meta = get_video_metadata(video)
        video_meta.update(
            {
                "width": w,
                "height": h,
                "orientation": "portrait" if h > w else ("landscape" if w > h else "square"),
            }
        )
        lq = assess_landmark_quality(
            landmarks_df=result["landmarks_data"],
            posture_df=result["posture_data"],
            total_video_frames=int(video_meta["total_frames"]),
        )
        judge_report, research_metrics = build_judge_review(
            video_meta=video_meta,
            element_results=element_results,
            posture_df=result["posture_data"],
            movement_df=result["movement_data"],
            landmarks_df=result["landmarks_data"],
            hold_report=result["hold_report"],
            cop_elements=(rope_mounts if result["action"] == "mount" else rope_dismounts),
            landmark_quality=lq,
        )

        ev_dir = EVIDENCE_DIR / result["video_id"]
        ev_requests = [
            {
                "key": f["fault_id"].lower(),
                "timestamp_seconds": f["timestamp_seconds"],
                "title": f["title"],
                "subtitle": f["cop_reference"]["criterion"],
                "severity": "fault",
            }
            for f in judge_report["possible_faults"]
        ] + [
            {
                "key": m["key"],
                "timestamp_seconds": m["timestamp_seconds"],
                "title": m["title"],
                "subtitle": m["description"],
                "severity": m["category"],
            }
            for m in judge_report["timestamps"]
            if m["category"] != "fault"
        ]
        saved_ev = export_evidence_frames(video_path, ev_dir, ev_requests, float(video_meta["fps"]))
        for f in judge_report["possible_faults"]:
            f["evidence_image_path"] = saved_ev.get(f["fault_id"].lower())
        for m in judge_report["timestamps"]:
            m["evidence_image_path"] = saved_ev.get(m["key"])
        judge_report["evidence_paths"]["evidence_images"] = sorted(set(saved_ev.values()))

        contract_errors = validate_report_contract(judge_report)
        if contract_errors:
            raise ValueError(f"Schema errors for {result['video_id']}: {contract_errors}")

        JUDGE_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        with open(JUDGE_REPORTS_DIR / f"{result['video_id']}_judge_report.json", "w", encoding="utf-8") as jrf:
            json.dump(judge_report, jrf, indent=2, ensure_ascii=False)

        report = build_assessment_report(result, video, research_metrics)
        output_file = ASSESSMENT_DIR / f"{result['video_id']}_assessment.json"
        with open(output_file, "w", encoding="utf-8") as file:
            json.dump(report, file, indent=4, ensure_ascii=False)

        research_rows.append(research_metrics)
        successful_reports += 1

    if research_rows:
        research_df = pd.DataFrame(research_rows)
        research_df.to_csv(RESEARCH_DIR / "research_summary.csv", index=False)
        with open(RESEARCH_DIR / "research_summary.json", "w", encoding="utf-8") as rf:
            json.dump(research_rows, rf, indent=4, ensure_ascii=False)

    print("Technical reports generated:", successful_reports)
    print("Technical assessments folder:", ASSESSMENT_DIR)
    print("Judge reports folder:", JUDGE_REPORTS_DIR)
    print("Research summary folder:", RESEARCH_DIR)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Mallakhamb AI Batch Research Evaluation & Pipeline Launcher."
    )
    parser.add_argument(
        "--research",
        action="store_true",
        help="Run batch evaluation across active Rope dataset videos.",
    )
    args = parser.parse_args()

    # Strictly CLI/module mode (legacy web server launch disabled per integration boundary)
    run_research_evaluation()
