"""
Unified End-to-End Mallakhamb AI/ML Analysis Pipeline & CLI.

Pipeline stages:
  1. Video Input & Validation (`video_validator.py`)
  2. Pose Detection (`pose_detection.py`, MediaPipe Tasks API)
  3. Posture & Body Alignment Analysis (`posture_analysis.py`)
  4. Landmark Quality Assessment (`posture_analysis.py`)
  5. Movement Feature Extraction (`movement_features.py`)
  6. Hold & Stability Analysis (`hold_stability.py`)
  7. Element Identification & Code of Points Execution Review (`judge_logic.py`)
  8. Explainable Evidence Frame Export (`evidence_exporter.py`)
  9. Technical Research Outputs (`research/` CSVs, logs, optional graphs)
 10. Standardized JSON Output for MERN Integration (`report_schema.py`)
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from cop_reference import get_elements, load_cop_reference, match_element
from evidence_exporter import export_evidence_frames
from hold_stability import determine_reliability, find_candidate_periods
from judge_logic import UNABLE_TO_IDENTIFY, build_judge_review
from movement_features import extract_movement_dataframe
from pose_detection import detect_pose_for_video
from posture_analysis import analyze_posture_dataframe, assess_landmark_quality
from report_schema import SCHEMA_VERSION, validate_report_contract
from video_validator import validate_video


AI_MODULE_DIR = SRC_DIR.parent
DEFAULT_REVIEWS_DIR = AI_MODULE_DIR / "outputs" / "reviews"


def _setup_logger(log_path: Path) -> logging.Logger:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(f"mallakhamb_pipeline_{id(log_path)}")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for handler in list(logger.handlers):
        handler.close()
    logger.handlers.clear()
    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(fh)
    return logger


def _close_logger(logger: logging.Logger) -> None:
    for handler in list(logger.handlers):
        handler.flush()
        handler.close()
    logger.handlers.clear()


def _build_error_report(
    video_id: str,
    video_path: Path,
    apparatus: str,
    category: str,
    error_message: str,
    validation_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a schema-valid failure report when video input cannot be processed."""
    meta = (validation_result or {}).get("metadata", {})
    warnings = list((validation_result or {}).get("warnings", []))
    errors = list((validation_result or {}).get("errors", []))
    limitations = errors + warnings + [
        "Video could not be processed; please upload a clear, readable video clip."
    ]
    app_title = apparatus.strip().title() if apparatus.strip().lower() in ("rope", "pole") else "Rope"
    cat_title = category.strip().title() if category.strip().lower() in ("mount", "dismount") else "Unknown"

    empty_summary = {
        "summary_paragraph": f"Automated analysis could not run: {error_message}",
        "what_went_well": [],
        "areas_needing_attention": [error_message],
        "possible_faults_requiring_review": [],
        "judge_verification_checklist": [
            "Verify the uploaded video file plays properly and re-submit for analysis."
        ],
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "processing_status": "failed",
        "error_message": error_message,
        "video_metadata": {
            "video_id": video_id,
            "filename": meta.get("filename") or video_path.name,
            "width": int(meta.get("width") or 0),
            "height": int(meta.get("height") or 0),
            "orientation": str(meta.get("orientation") or "unknown"),
            "fps": float(meta.get("fps") or 0.0),
            "total_frames": int(meta.get("total_frames") or 0),
            "duration_seconds": float(meta.get("duration_seconds") or 0.0),
            "duration_label": f"{float(meta.get('duration_seconds') or 0.0):.2f}s",
            "file_size_bytes": int(meta.get("file_size_bytes") or 0),
            "validation_status": str((validation_result or {}).get("status") or "invalid"),
            "validation_warnings": warnings,
        },
        "apparatus": app_title,
        "category": cat_title,
        "category_detection": {
            "detected_automatically": False,
            "confidence": "low",
            "rationale": error_message,
        },
        "identified_element": UNABLE_TO_IDENTIFY,
        "identification_confidence": "unable_to_identify",
        "overall_assessment_status": "processing_failed",
        "judge_report": {
            "A_performance_overview": {
                "video_name": video_path.name,
                "apparatus": app_title,
                "category": cat_title,
                "identified_element": UNABLE_TO_IDENTIFY,
                "identification_confidence": "unable_to_identify",
                "overall_assessment_status": "processing_failed",
                "duration_label": "0.00s",
            },
            "B_element_identification": {
                "identified_element": UNABLE_TO_IDENTIFY,
                "confidence": "unable_to_identify",
                "cop_difficulty_category": None,
                "cop_page": None,
                "action_type": f"{app_title} {cat_title}",
                "visual_evidence": [],
                "uncertainty_note": error_message,
                "explanation": error_message,
            },
            "C_what_went_well": [],
            "D_body_position_and_alignment": {
                "status": "Not Assessed",
                "summary": error_message,
                "observations": [],
            },
            "E_movement_control_and_balance": {
                "status": "Not Assessed",
                "summary": error_message,
                "observations": [],
                "interruptions_detected": [],
            },
            "F_hold_analysis": {
                "status": "Not Assessed",
                "summary": error_message,
                "candidate_holds": [],
                "limitations": limitations,
            },
            "G_possible_execution_faults": [],
            "H_completion_and_landing": {
                "applicable": cat_title == "Dismount",
                "status": "Not Assessed",
                "summary": error_message,
                "visible_completion_confirmed": False,
                "timestamp_seconds": None,
                "limitations": limitations,
            },
            "I_video_quality_and_limitations": {
                "clarity_status": "Invalid / Unreadable Video",
                "sufficient_for_assessment": False,
                "issues_detected": errors + warnings,
                "limitations": limitations,
            },
            "J_overall_performance_summary": empty_summary,
        },
        "positive_observations": [],
        "posture_observations": [],
        "movement_and_balance_observations": [],
        "hold_observations": {
            "status": "Not Assessed",
            "summary": error_message,
            "candidate_holds": [],
            "limitations": limitations,
        },
        "possible_faults": [],
        "timestamps": [],
        "cop_references": [],
        "evidence_paths": {
            "annotated_video_path": None,
            "evidence_images": [],
            "research_dir": None,
        },
        "video_quality_limitations": limitations,
        "overall_summary": empty_summary,
        "human_verification_requirements": {
            "human_judge_has_final_authority": True,
            "ai_assigns_scores_or_deductions": False,
            "review_priority": "processing_failed",
            "items_to_verify": empty_summary["judge_verification_checklist"],
            "decision": {
                "status": "Pending",
                "confirmed_element": None,
                "comments": None,
            },
        },
    }


def _compute_hold_summary(movement_df: pd.DataFrame) -> dict[str, Any]:
    if movement_df is None or movement_df.empty:
        return {
            "candidate_period_count": 0,
            "candidate_periods": [],
            "reliability": {
                "status": "insufficient_data",
                "message": "No valid posture frames were available for hold analysis.",
            },
        }
    try:
        threshold, periods, analysed_df = find_candidate_periods(movement_df)
        reliability = determine_reliability(periods, analysed_df)
        return {
            "robust_speed_threshold_deg_per_sec": round(threshold, 3),
            "candidate_period_count": len(periods),
            "candidate_periods": periods,
            "reliability": reliability,
        }
    except Exception as exc:
        return {
            "candidate_period_count": 0,
            "candidate_periods": [],
            "reliability": {
                "status": "insufficient_data",
                "message": f"Hold stability could not be computed: {exc}",
            },
        }


def analyze_video(
    video_path: str | Path,
    apparatus: str = "rope",
    category: str = "auto",
    declared_element: str = "",
    video_id: str | None = None,
    output_dir: str | Path | None = None,
    json_out: str | Path | None = None,
    annotate_video: bool = False,
    generate_graphs: bool = False,
    reuse_landmarks_csv: str | Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """
    Execute the complete AI/ML analysis pipeline on `video_path`.

    Returns `(standard_report, research_metrics)`.
    """
    src_path = Path(video_path)
    rid = video_id or f"REV_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    out_root = Path(output_dir) if output_dir else (DEFAULT_REVIEWS_DIR / rid)
    research_dir = out_root / "research"
    evidence_dir = out_root / "evidence"
    out_root.mkdir(parents=True, exist_ok=True)
    research_dir.mkdir(parents=True, exist_ok=True)

    logger = _setup_logger(research_dir / "processing.log")
    try:
        logger.info("Starting analysis for %s (id=%s, apparatus=%s, category=%s)", src_path, rid, apparatus, category)

        # 1. Video validation
        validation = validate_video(src_path)
        if not validation["is_valid"]:
            err_msg = "; ".join(validation["errors"]) or "Video validation failed."
            logger.error("Validation failed: %s", err_msg)
            err_report = _build_error_report(rid, src_path, apparatus, category, err_msg, validation)
            report_path = Path(json_out) if json_out else (out_root / "judge_report.json")
            report_path.parent.mkdir(parents=True, exist_ok=True)
            with open(report_path, "w", encoding="utf-8") as jf:
                json.dump(err_report, jf, indent=2, ensure_ascii=False)
            return err_report, {"video_id": rid, "processing_status": "failed", "error": err_msg}

        vmeta = validation["metadata"]
        landmarks_csv = research_dir / "pose_landmarks.csv"
        posture_csv = research_dir / "posture_analysis.csv"
        movement_csv = research_dir / "movement_features.csv"
        hold_json = research_dir / "hold_stability.json"
        quality_json = research_dir / "landmark_quality.json"
        annotated_video_path = (research_dir / "pose_detected.mp4") if annotate_video else None

        # 2. Pose detection (or reuse existing landmarks CSV in batch/test mode)
        if reuse_landmarks_csv and Path(reuse_landmarks_csv).exists():
            logger.info("Reusing pre-extracted pose landmarks: %s", reuse_landmarks_csv)
            landmarks_df = pd.read_csv(reuse_landmarks_csv)
            landmarks_df.to_csv(landmarks_csv, index=False)
            pose_info = {
                "fps": vmeta["fps"],
                "width": vmeta["width"],
                "height": vmeta["height"],
                "orientation": vmeta["orientation"],
                "total_frames": vmeta["total_frames"],
                "detected_frames": int(landmarks_df["frame"].nunique()) if not landmarks_df.empty else 0,
                "duration_seconds": vmeta["duration_seconds"],
            }
        else:
            logger.info("Running MediaPipe PoseLandmarker...")
            pose_info = detect_pose_for_video(
                video_path=src_path,
                landmarks_csv=landmarks_csv,
                annotated_video_path=annotated_video_path,
            )
            landmarks_df = pd.read_csv(landmarks_csv) if landmarks_csv.exists() else pd.DataFrame()

        # 3. Posture analysis & Landmark quality assessment
        posture_df = analyze_posture_dataframe(
            video_id=rid,
            landmarks_df=landmarks_df,
            width=int(pose_info["width"]),
            height=int(pose_info["height"]),
        )
        posture_df.to_csv(posture_csv, index=False)

        landmark_quality = assess_landmark_quality(
            landmarks_df=landmarks_df,
            posture_df=posture_df,
            total_video_frames=int(pose_info["total_frames"]),
        )
        with open(quality_json, "w", encoding="utf-8") as qf:
            json.dump(landmark_quality, qf, indent=2, ensure_ascii=False)

        # 4. Movement feature extraction
        movement_df = extract_movement_dataframe(posture_df, float(pose_info["fps"]))
        movement_df.to_csv(movement_csv, index=False)

        # 5. Hold & stability analysis
        hold_report = _compute_hold_summary(movement_df)
        with open(hold_json, "w", encoding="utf-8") as hf:
            json.dump(hold_report, hf, indent=2, ensure_ascii=False)

        # Optional diagnostic posture graphs (research only)
        if generate_graphs and not posture_df.empty:
            try:
                from visualize_posture import visualize_video

                visualize_video(posture_csv, rid)
            except Exception as g_exc:
                logger.warning("Could not generate posture graphs: %s", g_exc)

        # 6. Code of Points lookup
        cop_data = load_cop_reference()
        app_key = apparatus.strip().lower()
        if app_key not in cop_data["apparatus"]:
            app_key = "rope"

        cat_key = category.strip().lower()
        if cat_key in ("mount", "dismount"):
            cop_elements = get_elements(app_key, cat_key)
        else:
            cop_elements = get_elements(app_key, "mounts") + get_elements(app_key, "dismounts")

        element_results: list[dict[str, Any]] = []
        declared_clean = str(declared_element or "").strip()
        if declared_clean and declared_clean.lower() not in ("unknown", "auto", "none", "unverified", "not specified"):
            for part in [p.strip() for p in declared_clean.split(";") if p.strip()]:
                matched = match_element(part, app_key, cat_key if cat_key in ("mount", "dismount") else None)
                element_results.append(
                    {
                        "candidate": part,
                        "reference_match": matched is not None,
                        "official_element": matched["name"] if matched else None,
                        "difficulty_category": matched["category"] if matched else None,
                        "cop_page": matched.get("cop_page") if matched else None,
                    }
                )

        video_meta = {
            "video_id": rid,
            "apparatus": app_key.title(),
            "action": cat_key,
            "filename": src_path.name,
            "width": int(pose_info["width"]),
            "height": int(pose_info["height"]),
            "orientation": pose_info["orientation"],
            "fps": float(pose_info["fps"]),
            "total_frames": int(pose_info["total_frames"]),
            "duration_seconds": float(pose_info["duration_seconds"]),
            "file_size_bytes": int(vmeta["file_size_bytes"]),
            "observed_movement": declared_clean or "Unknown",
            "cop_candidate": declared_clean or "Unverified",
            "annotated_video_path": str(annotated_video_path.resolve()) if (annotated_video_path and annotated_video_path.exists()) else None,
            "research_dir": str(research_dir.resolve()),
        }

        # 7. Explainable judge reasoning & report building
        standard_report, research_metrics = build_judge_review(
            video_meta=video_meta,
            element_results=element_results,
            posture_df=posture_df,
            movement_df=movement_df,
            landmarks_df=landmarks_df,
            hold_report=hold_report,
            cop_elements=cop_elements,
            landmark_quality=landmark_quality,
            validation_result=validation,
        )

        # 8. Export explainable evidence frames for possible faults & key moments
        ev_requests: list[dict[str, Any]] = []
        for f in standard_report["possible_faults"]:
            ev_requests.append(
                {
                    "key": f["fault_id"].lower(),
                    "timestamp_seconds": f["timestamp_seconds"],
                    "title": f["title"],
                    "subtitle": f["cop_reference"]["criterion"],
                    "severity": "fault",
                }
            )
        for m in standard_report["timestamps"]:
            if m["category"] != "fault":
                ev_requests.append(
                    {
                        "key": m["key"],
                        "timestamp_seconds": m["timestamp_seconds"],
                        "title": m["title"],
                        "subtitle": m["description"],
                        "severity": m["category"],
                    }
                )

        saved_evidence = export_evidence_frames(
            video_path=src_path,
            evidence_dir=evidence_dir,
            requests=ev_requests,
            fps=float(pose_info["fps"]),
        )

        for f in standard_report["possible_faults"]:
            f["evidence_image_path"] = saved_evidence.get(f["fault_id"].lower())
        for m in standard_report["timestamps"]:
            m["evidence_image_path"] = saved_evidence.get(m["key"])
        standard_report["evidence_paths"]["evidence_images"] = sorted(set(saved_evidence.values()))

        # 9. Validate contract & persist JSON outputs
        contract_errors = validate_report_contract(standard_report)
        if contract_errors:
            logger.error("Schema validation errors: %s", contract_errors)
            raise ValueError(f"Generated report failed schema validation: {contract_errors}")

        report_path = Path(json_out) if json_out else (out_root / "judge_report.json")
        report_path.parent.mkdir(parents=True, exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as jf:
            json.dump(standard_report, jf, indent=2, ensure_ascii=False)

        tech_path = research_dir / "technical_metrics.json"
        with open(tech_path, "w", encoding="utf-8") as tf:
            json.dump(
                {
                    "video_id": rid,
                    "validation": validation,
                    "landmark_quality": landmark_quality,
                    "hold_stability": hold_report,
                    "research_metrics": research_metrics,
                },
                tf,
                indent=2,
                ensure_ascii=False,
            )

        logger.info(
            "Completed analysis (%s): element='%s' (%s), faults=%d, status=%s",
            rid,
            standard_report["identified_element"],
            standard_report["identification_confidence"],
            len(standard_report["possible_faults"]),
            standard_report["overall_assessment_status"],
        )
        return standard_report, research_metrics
    finally:
        _close_logger(logger)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Mallakhamb AI-Assisted Video Analysis Pipeline (CLI for Node.js/MERN Integration)"
    )
    parser.add_argument("--video", required=True, help="Path to the input video file.")
    parser.add_argument("--apparatus", default="rope", choices=["rope", "pole"], help="Apparatus type.")
    parser.add_argument("--category", default="auto", choices=["auto", "mount", "dismount"], help="Movement category.")
    parser.add_argument("--declared-element", default="", help="Optional Code of Points element name.")
    parser.add_argument("--video-id", default=None, help="Optional custom review/video ID.")
    parser.add_argument("--output-dir", default=None, help="Directory to store report, evidence frames, and research CSVs.")
    parser.add_argument("--json-out", default=None, help="Optional explicit path for the standard judge_report.json.")
    parser.add_argument("--annotate-video", action="store_true", help="Also export pose_detected.mp4 in research/.")
    parser.add_argument("--generate-graphs", action="store_true", help="Also generate diagnostic posture plots.")
    parser.add_argument("--print-json", action="store_true", help="Print the final standard JSON report to stdout.")

    args = parser.parse_args()
    report, _ = analyze_video(
        video_path=args.video,
        apparatus=args.apparatus,
        category=args.category,
        declared_element=args.declared_element,
        video_id=args.video_id,
        output_dir=args.output_dir,
        json_out=args.json_out,
        annotate_video=args.annotate_video,
        generate_graphs=args.generate_graphs,
    )

    if args.print_json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        print(
            json.dumps(
                {
                    "ok": report["processing_status"] != "failed",
                    "processing_status": report["processing_status"],
                    "video_id": report["video_metadata"]["video_id"],
                    "identified_element": report["identified_element"],
                    "overall_assessment_status": report["overall_assessment_status"],
                    "error_message": report["error_message"],
                },
                ensure_ascii=False,
            )
        )

    return 0 if report["processing_status"] != "failed" else 1


if __name__ == "__main__":
    sys.exit(main())
