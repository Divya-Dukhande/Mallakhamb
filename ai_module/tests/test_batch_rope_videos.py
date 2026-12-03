"""Integration tests across all 8 active Rope Mallakhamb videos."""

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

AI_MODULE_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AI_MODULE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import judge_logic
import pipeline
import report_schema


class TestEightActiveRopeVideos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        inv_path = AI_MODULE_DIR / "data" / "rope" / "video_inventory.csv"
        with open(inv_path, "r", newline="", encoding="utf-8-sig") as f:
            cls.inventory = list(csv.DictReader(f))

    def test_inventory_has_three_mounts_and_five_dismounts(self):
        self.assertEqual(len(self.inventory), 8)
        mounts = [v for v in self.inventory if v["action"].strip().lower() == "mount"]
        dismounts = [v for v in self.inventory if v["action"].strip().lower() == "dismount"]
        self.assertEqual(len(mounts), 3)
        self.assertEqual(len(dismounts), 5)

    def test_all_eight_judge_reports_valid_and_honest(self):
        reports_dir = AI_MODULE_DIR / "outputs" / "rope" / "rerun_evaluation" / "judge_reports"
        for row in self.inventory:
            vid = row["video_id"].strip()
            report_file = reports_dir / f"{vid}_judge_report.json"
            self.assertTrue(report_file.exists(), f"Missing judge report for {vid}")

            with open(report_file, "r", encoding="utf-8") as rf:
                report = json.load(rf)

            errors = report_schema.validate_report_contract(report)
            self.assertEqual(errors, [], f"Schema errors for {vid}: {errors}")

            # Verify no raw AI technical terminology leaks into judge_report strings
            jr_text = json.dumps(report["judge_report"]).lower()
            self.assertNotIn("landmark_index", jr_text)
            self.assertNotIn("mediapipe", jr_text)
            self.assertNotIn("_smoothed", jr_text)

            # Verify unverified dismounts do NOT force a fake CoP element name
            if row["cop_candidate"].strip().lower() == "unverified":
                self.assertEqual(report["identified_element"], judge_logic.UNABLE_TO_IDENTIFY)
                self.assertEqual(report["identification_confidence"], "unable_to_identify")

            # Verify every evidence image referenced actually exists on disk
            for img_path in report["evidence_paths"]["evidence_images"]:
                self.assertTrue(Path(img_path).exists(), f"Missing evidence image: {img_path}")

    def test_blind_pipeline_cli_mode_on_all_eight_reusing_landmarks(self):
        """
        Verify the unified pipeline runs cleanly in blind mode (no declared label,
        category='auto') on all 8 videos and never falsely classifies M03.
        """
        processed_dir = AI_MODULE_DIR / "outputs" / "rope" / "processed" / "pose_detection_rerun"
        with tempfile.TemporaryDirectory() as tmp:
            for row in self.inventory:
                vid = row["video_id"].strip()
                action = row["action"].strip().lower()
                fname = row["filename"].strip()
                video_path = AI_MODULE_DIR / "data" / "rope" / f"{action}s" / fname
                lm_csv = next(processed_dir.glob(f"{vid}_*/pose_landmarks.csv"))

                out_dir = Path(tmp) / vid
                report, _ = pipeline.analyze_video(
                    video_path=video_path,
                    apparatus="rope",
                    category="auto",
                    declared_element="",
                    video_id=f"BLIND_{vid}",
                    output_dir=out_dir,
                    reuse_landmarks_csv=lm_csv,
                )
                self.assertIn(report["processing_status"], ("completed", "completed_with_limitations"))
                self.assertEqual(report_schema.validate_report_contract(report), [])

                if vid == "M03":
                    self.assertNotIn("straddle", report["identified_element"].lower())


if __name__ == "__main__":
    unittest.main()
