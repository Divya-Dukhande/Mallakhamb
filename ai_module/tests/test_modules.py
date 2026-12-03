"""Unit tests for core AI/ML pipeline modules (validation, CoP, posture, movement, holds)."""

import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

AI_MODULE_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AI_MODULE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import cop_reference
import hold_stability
import movement_features
import posture_analysis
import video_validator


def _write_synthetic_video(path: Path, width: int, height: int, fps: float, num_frames: int) -> None:
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, fps, (width, height))
    frame = np.zeros((height, width, 3), dtype=np.uint8)
    for i in range(num_frames):
        frame[:, :] = ((i * 7) % 255, 60, 120)
        writer.write(frame)
    writer.release()


class TestVideoValidator(unittest.TestCase):
    def test_missing_and_empty_files(self):
        res_missing = video_validator.validate_video(AI_MODULE_DIR / "nonexistent_video.mp4")
        self.assertFalse(res_missing["is_valid"])
        self.assertEqual(res_missing["status"], "invalid")

        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty.mp4"
            empty.write_bytes(b"")
            res_empty = video_validator.validate_video(empty)
            self.assertFalse(res_empty["is_valid"])
            self.assertEqual(res_empty["status"], "invalid")

    def test_landscape_and_too_short_synthetic_videos(self):
        with tempfile.TemporaryDirectory() as tmp:
            land_path = Path(tmp) / "landscape.mp4"
            _write_synthetic_video(land_path, width=640, height=360, fps=30.0, num_frames=45)
            res_land = video_validator.validate_video(land_path)
            self.assertTrue(res_land["is_valid"])
            self.assertEqual(res_land["metadata"]["orientation"], "landscape")
            self.assertEqual(res_land["metadata"]["width"], 640)
            self.assertEqual(res_land["metadata"]["height"], 360)

            short_path = Path(tmp) / "too_short.mp4"
            _write_synthetic_video(short_path, width=480, height=640, fps=30.0, num_frames=6)
            res_short = video_validator.validate_video(short_path)
            self.assertFalse(res_short["is_valid"])

    def test_real_portrait_rope_video(self):
        m03 = AI_MODULE_DIR / "data" / "rope" / "mounts" / "jump_and_catch.mp4"
        res = video_validator.validate_video(m03)
        self.assertTrue(res["is_valid"])
        self.assertEqual(res["metadata"]["orientation"], "portrait")
        self.assertGreater(res["metadata"]["duration_seconds"], 3.0)


class TestCopReference(unittest.TestCase):
    def test_element_matching_and_non_invention(self):
        el = cop_reference.match_element("Jump and Catch", "rope", "mount")
        self.assertIsNotNone(el)
        self.assertEqual(el["name"], "Jump & Catch")
        self.assertEqual(el["category"], "A")

        unmatched = cop_reference.match_element("Bajrang Back", "rope", "dismount")
        self.assertIsNone(unmatched)

    def test_fault_cop_mapping(self):
        ref = cop_reference.lookup_cop_fault_reference("knee_bending")
        self.assertEqual(ref["cop_page"], 22)
        self.assertIn("posture", ref["criterion"].lower())


class TestPostureMovementAndHold(unittest.TestCase):
    def test_circular_smoothing_prevents_inversion_wraparound_spikes(self):
        # Simulate an athlete inverted across -178 / +178 degrees
        raw_angles = pd.Series([-178.0, -179.0, 179.0, 178.0, -179.5])
        smoothed = posture_analysis._circular_median_smooth(raw_angles, period_deg=360.0, window=5)
        for val in smoothed:
            self.assertGreater(abs(val), 170.0)

    def test_gap_aware_velocity_masks_long_pose_gaps(self):
        frames = [0, 1, 2, 3, 25, 26, 27]  # large gap between frame 3 and 25
        posture_df = pd.DataFrame(
            {
                "video_id": ["GAP"] * len(frames),
                "frame": frames,
                "left_elbow_angle_smoothed": [160.0, 161.0, 162.0, 163.0, 80.0, 81.0, 82.0],
                "right_elbow_angle_smoothed": [160.0] * len(frames),
                "left_knee_angle_smoothed": [170.0] * len(frames),
                "right_knee_angle_smoothed": [170.0] * len(frames),
                "shoulder_alignment_smoothed": [0.0] * len(frames),
                "hip_alignment_smoothed": [0.0] * len(frames),
                "torso_lean_smoothed": [0.0] * len(frames),
                "torso_vertical_angle_smoothed": [0.0] * len(frames),
            }
        )
        mf = movement_features.extract_movement_dataframe(posture_df, fps=30.0)
        # Velocity across the 22-frame gap (row index 4, frame 25) must be NaN
        self.assertTrue(pd.isna(mf.loc[mf["frame"] == 25, "left_elbow_angle_change_deg_per_sec"].iloc[0]))

    def test_hold_stability_rejects_fast_movement_and_detects_steady_mid_hold(self):
        # Fast clip (every frame moving > 120 deg/s) should yield 0 holds
        fast_df = pd.DataFrame(
            {
                "frame": list(range(60)),
                "timestamp_seconds": [i / 30.0 for i in range(60)],
                "left_elbow_angle_change_deg_per_sec": [140.0] * 60,
                "right_elbow_angle_change_deg_per_sec": [130.0] * 60,
                "left_knee_angle_change_deg_per_sec": [150.0] * 60,
                "right_knee_angle_change_deg_per_sec": [145.0] * 60,
            }
        )
        _, fast_periods, _ = hold_stability.find_candidate_periods(fast_df)
        self.assertEqual(len(fast_periods), 0)

        # Steady mid-performance segment (frames 25..50 -> ~0.83s)
        speeds = [140.0] * 25 + [3.0] * 26 + [120.0] * 25
        vis_cols = {col: [0.95] * len(speeds) for col in hold_stability.VISIBILITY_COLUMNS}
        steady_df = pd.DataFrame(
            {
                "frame": list(range(len(speeds))),
                "timestamp_seconds": [i / 30.0 for i in range(len(speeds))],
                "left_elbow_angle_change_deg_per_sec": speeds,
                "right_elbow_angle_change_deg_per_sec": speeds,
                "left_knee_angle_change_deg_per_sec": speeds,
                "right_knee_angle_change_deg_per_sec": speeds,
                **vis_cols,
            }
        )
        _, periods, analysed = hold_stability.find_candidate_periods(steady_df)
        self.assertEqual(len(periods), 1)
        self.assertEqual(periods[0]["context"], "mid_performance")
        self.assertGreaterEqual(periods[0]["duration_seconds"], 0.75)
        rel = hold_stability.determine_reliability(periods, analysed)
        self.assertEqual(rel["status"], "candidate_detected_good_visibility")


if __name__ == "__main__":
    unittest.main()
