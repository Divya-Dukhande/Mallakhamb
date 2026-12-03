"""Tests for standardized JSON schema compliance and conservative judge reasoning."""

import sys
import unittest
from pathlib import Path

import pandas as pd

AI_MODULE_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AI_MODULE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import cop_reference
import judge_logic
import posture_analysis
import report_schema


class TestSchemaAndJudgeLogic(unittest.TestCase):
    def test_empty_frames_handled_honestly_and_validates_schema(self):
        empty_posture = posture_analysis.analyze_posture_dataframe("EMPTY", pd.DataFrame(), 1080, 1920)
        empty_move = pd.DataFrame(columns=["frame", "timestamp_seconds", "mean_joint_movement_speed"])
        lq = posture_analysis.assess_landmark_quality(pd.DataFrame(), empty_posture, 60)

        report, _ = judge_logic.build_judge_review(
            video_meta={
                "video_id": "EMPTY_TEST",
                "apparatus": "Rope",
                "action": "auto",
                "filename": "empty.mp4",
                "width": 1080,
                "height": 1920,
                "orientation": "portrait",
                "fps": 30.0,
                "total_frames": 60,
                "duration_seconds": 2.0,
            },
            element_results=[],
            posture_df=empty_posture,
            movement_df=empty_move,
            landmarks_df=pd.DataFrame(),
            hold_report=None,
            cop_elements=cop_reference.get_elements("rope", "mounts"),
            landmark_quality=lq,
        )

        self.assertEqual(report["identified_element"], judge_logic.UNABLE_TO_IDENTIFY)
        self.assertEqual(report["identification_confidence"], "unable_to_identify")
        self.assertEqual(report["possible_faults"], [])
        self.assertFalse(report["judge_report"]["I_video_quality_and_limitations"]["sufficient_for_assessment"])
        self.assertEqual(report_schema.validate_report_contract(report), [])

    def test_contract_validation_catches_missing_human_verification(self):
        bad_report = {"schema_version": "1.0.0"}
        errors = report_schema.validate_report_contract(bad_report)
        self.assertGreater(len(errors), 5)


if __name__ == "__main__":
    unittest.main()
