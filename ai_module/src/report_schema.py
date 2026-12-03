"""
Standard JSON Contract and Schema Validation for Divya's MERN Application.

Ensures every processed video produces an identical, predictable JSON structure
covering Sections A through J of the judge performance report plus consistent
top-level integration keys.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "1.0.0"

REQUIRED_TOP_LEVEL_KEYS: dict[str, type] = {
    "schema_version": str,
    "processing_status": str,
    "error_message": (str, type(None)),
    "video_metadata": dict,
    "apparatus": str,
    "category": str,
    "category_detection": dict,
    "identified_element": str,
    "identification_confidence": str,
    "overall_assessment_status": str,
    "judge_report": dict,
    "positive_observations": list,
    "posture_observations": list,
    "movement_and_balance_observations": list,
    "hold_observations": dict,
    "possible_faults": list,
    "timestamps": list,
    "cop_references": list,
    "evidence_paths": dict,
    "video_quality_limitations": list,
    "overall_summary": dict,
    "human_verification_requirements": dict,
}

REQUIRED_JUDGE_REPORT_SECTIONS = [
    "A_performance_overview",
    "B_element_identification",
    "C_what_went_well",
    "D_body_position_and_alignment",
    "E_movement_control_and_balance",
    "F_hold_analysis",
    "G_possible_execution_faults",
    "H_completion_and_landing",
    "I_video_quality_and_limitations",
    "J_overall_performance_summary",
]

REQUIRED_FAULT_KEYS = [
    "fault_id",
    "title",
    "description",
    "timestamp_seconds",
    "timestamp_label",
    "time_window",
    "cop_reference",
    "visual_evidence_explanation",
    "evidence_image_path",
    "evidence_quality",
    "confidence",
    "human_verification_required",
]


def validate_report_contract(report: dict[str, Any]) -> list[str]:
    """
    Validate that `report` conforms strictly to the standard MERN integration contract.
    Returns a list of human-readable error strings (empty list means valid).
    """
    errors: list[str] = []
    if not isinstance(report, dict):
        return ["Report must be a JSON object."]

    for key, expected_type in REQUIRED_TOP_LEVEL_KEYS.items():
        if key not in report:
            errors.append(f"Missing top-level key: {key}")
        elif not isinstance(report[key], expected_type):
            errors.append(f"Invalid type for '{key}': expected {expected_type}, got {type(report[key])}")

    judge_report = report.get("judge_report")
    if isinstance(judge_report, dict):
        for sec in REQUIRED_JUDGE_REPORT_SECTIONS:
            if sec not in judge_report:
                errors.append(f"Missing judge_report section: {sec}")

    for idx, fault in enumerate(report.get("possible_faults", [])):
        if not isinstance(fault, dict):
            errors.append(f"possible_faults[{idx}] must be an object.")
            continue
        for fkey in REQUIRED_FAULT_KEYS:
            if fkey not in fault:
                errors.append(f"possible_faults[{idx}] missing '{fkey}'")
        if fault.get("human_verification_required") is not True:
            errors.append(f"possible_faults[{idx}].human_verification_required must be true")
        cop_ref = fault.get("cop_reference")
        if not isinstance(cop_ref, dict) or not cop_ref.get("criterion"):
            errors.append(f"possible_faults[{idx}].cop_reference must include a Code of Points criterion")

    hvr = report.get("human_verification_requirements", {})
    if isinstance(hvr, dict):
        if hvr.get("human_judge_has_final_authority") is not True:
            errors.append("human_verification_requirements.human_judge_has_final_authority must be true")
        if hvr.get("ai_assigns_scores_or_deductions") is not False:
            errors.append("human_verification_requirements.ai_assigns_scores_or_deductions must be false")

    return errors


def build_json_schema_document() -> dict[str, Any]:
    """Return a formal JSON Schema (Draft 2020-12) describing the standard output."""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://mallakhamb-ai.local/schemas/judge_report.schema.json",
        "title": "Mallakhamb AI Judge Decision-Support Report",
        "type": "object",
        "required": list(REQUIRED_TOP_LEVEL_KEYS.keys()),
        "properties": {
            "schema_version": {"type": "string", "const": SCHEMA_VERSION},
            "processing_status": {
                "type": "string",
                "enum": ["completed", "completed_with_limitations", "failed"],
            },
            "error_message": {"type": ["string", "null"]},
            "video_metadata": {
                "type": "object",
                "required": [
                    "video_id", "filename", "width", "height", "orientation",
                    "fps", "total_frames", "duration_seconds", "duration_label",
                    "validation_status", "validation_warnings",
                ],
                "properties": {
                    "video_id": {"type": "string"},
                    "filename": {"type": "string"},
                    "width": {"type": "integer"},
                    "height": {"type": "integer"},
                    "orientation": {"type": "string", "enum": ["portrait", "landscape", "square", "unknown"]},
                    "fps": {"type": "number"},
                    "total_frames": {"type": "integer"},
                    "duration_seconds": {"type": "number"},
                    "duration_label": {"type": "string"},
                    "validation_status": {"type": "string"},
                    "validation_warnings": {"type": "array", "items": {"type": "string"}},
                },
            },
            "apparatus": {"type": "string", "enum": ["Rope", "Pole"]},
            "category": {"type": "string", "enum": ["Mount", "Dismount", "Unknown"]},
            "category_detection": {
                "type": "object",
                "required": ["detected_automatically", "confidence", "rationale"],
                "properties": {
                    "detected_automatically": {"type": "boolean"},
                    "confidence": {"type": "string", "enum": ["high", "moderate", "low"]},
                    "rationale": {"type": "string"},
                },
            },
            "identified_element": {"type": "string"},
            "identification_confidence": {
                "type": "string",
                "enum": [
                    "declared_supported",
                    "declared_unconfirmed",
                    "moderate_evidence",
                    "low_tentative",
                    "unable_to_identify",
                ],
            },
            "overall_assessment_status": {
                "type": "string",
                "enum": [
                    "ready_for_routine_review",
                    "closer_judge_review_recommended",
                    "limited_video_evidence",
                    "processing_failed",
                ],
            },
            "judge_report": {
                "type": "object",
                "required": REQUIRED_JUDGE_REPORT_SECTIONS,
            },
            "positive_observations": {"type": "array", "items": {"type": "string"}},
            "posture_observations": {"type": "array", "items": {"type": "string"}},
            "movement_and_balance_observations": {"type": "array", "items": {"type": "string"}},
            "hold_observations": {"type": "object"},
            "possible_faults": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": REQUIRED_FAULT_KEYS,
                    "properties": {
                        "fault_id": {"type": "string"},
                        "title": {"type": "string"},
                        "description": {"type": "string"},
                        "timestamp_seconds": {"type": "number"},
                        "timestamp_label": {"type": "string"},
                        "time_window": {"type": "string"},
                        "cop_reference": {
                            "type": "object",
                            "required": ["document", "criterion", "related_rule", "cop_page"],
                        },
                        "visual_evidence_explanation": {"type": "string"},
                        "evidence_image_path": {"type": ["string", "null"]},
                        "evidence_quality": {"type": "string"},
                        "confidence": {"type": "string", "enum": ["moderate", "low"]},
                        "human_verification_required": {"type": "boolean", "const": True},
                    },
                },
            },
            "timestamps": {"type": "array", "items": {"type": "object"}},
            "cop_references": {"type": "array", "items": {"type": "object"}},
            "evidence_paths": {
                "type": "object",
                "required": ["annotated_video_path", "evidence_images", "research_dir"],
            },
            "video_quality_limitations": {"type": "array", "items": {"type": "string"}},
            "overall_summary": {"type": "object"},
            "human_verification_requirements": {
                "type": "object",
                "required": [
                    "human_judge_has_final_authority",
                    "ai_assigns_scores_or_deductions",
                    "review_priority",
                    "items_to_verify",
                    "decision",
                ],
            },
        },
    }


def export_json_schema(output_path: str | Path) -> Path:
    dest = Path(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(build_json_schema_document(), f, indent=2, ensure_ascii=False)
    return dest
