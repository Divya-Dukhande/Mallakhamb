"""
Tests for Rope Dismount element identification, multi-signal Auto Detect,
Mount regression protection, poor-visibility uncertainty handling, and
judge_report JSON schema compliance.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
AI_MODULE_DIR = REPO_ROOT / "ai_module"
SRC_DIR = AI_MODULE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import cop_reference
import judge_logic
import movement_features
import pipeline
import posture_analysis
import report_schema
import rope_dismount_classifier


def _make_synthetic_dismount_data(
    *,
    num_frames: int = 120,
    fps: float = 30.0,
    pre_inverted: bool = False,
    salto: bool = False,
    turns: int = 0,
    straddle: bool = False,
    tuck_knees: bool = False,
    arch_straight: bool = True,
    descent: bool = True,
    visibility: float = 0.92,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Generate clean synthetic 33-landmark trajectories for unit testing distinct CoP dismount kinematics."""
    lm_names = [
        "NOSE", "LEFT_EYE_INNER", "LEFT_EYE", "LEFT_EYE_OUTER",
        "RIGHT_EYE_INNER", "RIGHT_EYE", "RIGHT_EYE_OUTER",
        "LEFT_EAR", "RIGHT_EAR", "MOUTH_LEFT", "MOUTH_RIGHT",
        "LEFT_SHOULDER", "RIGHT_SHOULDER", "LEFT_ELBOW", "RIGHT_ELBOW",
        "LEFT_WRIST", "RIGHT_WRIST", "LEFT_PINKY", "RIGHT_PINKY",
        "LEFT_INDEX", "RIGHT_INDEX", "LEFT_THUMB", "RIGHT_THUMB",
        "LEFT_HIP", "RIGHT_HIP", "LEFT_KNEE", "RIGHT_KNEE",
        "LEFT_ANKLE", "RIGHT_ANKLE", "LEFT_HEEL", "RIGHT_HEEL",
        "LEFT_FOOT_INDEX", "RIGHT_FOOT_INDEX",
    ]
    rows = []
    pre_end = int(num_frames * 0.30)
    land_start = int(num_frames * 0.72)

    for f in range(num_frames):
        ts_ms = int((f / fps) * 1000)
        in_pre = f < pre_end
        in_flight = pre_end <= f < land_start
        in_land = f >= land_start

        if not descent:
            hip_y = 0.74
        elif in_pre:
            hip_y = 0.38
        elif in_flight:
            prog = (f - pre_end) / max(1, land_start - pre_end)
            hip_y = 0.35 + 0.39 * prog
        else:
            hip_y = 0.74

        # Determine shoulder orientation relative to hip (upright vs inverted salto sweep)
        if in_pre and pre_inverted:
            sh_dy = +0.11
        elif in_flight and salto:
            prog = (f - pre_end) / max(1, land_start - pre_end)
            angle = 2.0 * np.pi * prog
            sh_dy = -0.11 * np.cos(angle)
        else:
            sh_dy = -0.11

        # Determine shoulder x offset (turns)
        sh_half = 0.08
        if turns == 1:
            if (in_flight and (f - pre_end) / max(1, land_start - pre_end) >= 0.45) or in_land:
                sh_half = -0.08
        elif turns >= 2 and in_flight:
            prog = (f - pre_end) / max(1, land_start - pre_end)
            if 0.28 <= prog < 0.65:
                sh_half = -0.08
            elif prog >= 0.65:
                sh_half = +0.08

        sh_y = hip_y + sh_dy
        knee_y = hip_y + (0.04 if (in_flight and tuck_knees) else (-0.11 if sh_dy > 0 else 0.11))
        ank_y = hip_y + (0.05 if (in_flight and tuck_knees) else (-0.21 if sh_dy > 0 else 0.21))
        ank_dx = 0.22 if (in_flight and straddle) else 0.05
        knee_x_off = 0.12 if (in_flight and tuck_knees) else (0.14 if (in_flight and straddle) else 0.05)

        elbow_y = sh_y + (0.01 if (in_flight and arch_straight) else 0.07)
        wrist_y = sh_y + (0.01 if (in_flight and arch_straight) else 0.13)
        elbow_dx = 0.16 if (in_flight and arch_straight) else 0.09
        wrist_dx = 0.25 if (in_flight and arch_straight) else 0.09

        coords = {n: (0.5, hip_y, 0.0) for n in lm_names}
        coords["NOSE"] = (0.5, sh_y + (-0.04 if sh_dy < 0 else 0.04), 0.0)
        coords["LEFT_SHOULDER"] = (0.5 + sh_half, sh_y, 0.0)
        coords["RIGHT_SHOULDER"] = (0.5 - sh_half, sh_y, 0.0)
        coords["LEFT_ELBOW"] = (0.5 + (elbow_dx if sh_half >= 0 else -elbow_dx), elbow_y, 0.0)
        coords["RIGHT_ELBOW"] = (0.5 - (elbow_dx if sh_half >= 0 else -elbow_dx), elbow_y, 0.0)
        coords["LEFT_WRIST"] = (0.5 + (wrist_dx if sh_half >= 0 else -wrist_dx), wrist_y, 0.0)
        coords["RIGHT_WRIST"] = (0.5 - (wrist_dx if sh_half >= 0 else -wrist_dx), wrist_y, 0.0)
        coords["LEFT_HIP"] = (0.5 + 0.05, hip_y, 0.0)
        coords["RIGHT_HIP"] = (0.5 - 0.05, hip_y, 0.0)
        coords["LEFT_KNEE"] = (0.5 + knee_x_off, knee_y, 0.0)
        coords["RIGHT_KNEE"] = (0.5 - knee_x_off, knee_y, 0.0)
        coords["LEFT_ANKLE"] = (0.5 + ank_dx, ank_y, 0.0)
        coords["RIGHT_ANKLE"] = (0.5 - ank_dx, ank_y, 0.0)

        for idx, name in enumerate(lm_names):
            x, y, z = coords[name]
            rows.append(
                {
                    "frame": f,
                    "timestamp_ms": ts_ms,
                    "landmark_index": idx,
                    "landmark_name": name,
                    "x": x,
                    "y": y,
                    "z": z,
                    "visibility": visibility,
                    "presence": visibility,
                }
            )

    lm_df = pd.DataFrame(rows)
    post_df = posture_analysis.analyze_posture_dataframe("SYNTH_DIS", lm_df, 1080, 1920)
    move_df = movement_features.extract_movement_dataframe(post_df, fps)
    lq = posture_analysis.assess_landmark_quality(lm_df, post_df, num_frames)
    meta = {
        "video_id": "SYNTH_DIS",
        "apparatus": "Rope",
        "action": "dismount",
        "filename": "synth_dismount.mp4",
        "width": 1080,
        "height": 1920,
        "orientation": "portrait",
        "fps": fps,
        "total_frames": num_frames,
        "duration_seconds": num_frames / fps,
    }
    return lm_df, post_df, move_df, {"lq": lq, "meta": meta}


class TestRopeDismountIdentification(unittest.TestCase):
    def test_distinguishes_individual_cop_dismount_elements(self):
        cop_dismounts = cop_reference.get_elements("rope", "dismounts")

        # 1. Straddle Back Salto
        lm, post, move, extra = _make_synthetic_dismount_data(salto=True, straddle=True, turns=0, arch_straight=False)
        sig = judge_logic._extract_motion_signals(post, move, lm, None, extra["meta"], extra["lq"])
        feat = rope_dismount_classifier.extract_dismount_features(post, move, lm, sig, extra["meta"])
        res = rope_dismount_classifier.classify_rope_dismount(cop_dismounts, feat, sig, extra["lq"])
        self.assertIsNotNone(res)
        self.assertEqual(res["element"]["name"], "Straddle Back Salto")

        # 2. Bajrang 1/2 Turn, Front Salto
        lm, post, move, extra = _make_synthetic_dismount_data(pre_inverted=True, salto=True, turns=1, arch_straight=False)
        sig = judge_logic._extract_motion_signals(post, move, lm, None, extra["meta"], extra["lq"])
        feat = rope_dismount_classifier.extract_dismount_features(post, move, lm, sig, extra["meta"])
        res = rope_dismount_classifier.classify_rope_dismount(cop_dismounts, feat, sig, extra["lq"])
        self.assertIsNotNone(res)
        self.assertEqual(res["element"]["name"], "Bajrang ½ Turn, Front Salto")

        # 3. Mayurphankhi (extended arched, no salto, no turn)
        lm, post, move, extra = _make_synthetic_dismount_data(salto=False, turns=0, arch_straight=True)
        sig = judge_logic._extract_motion_signals(post, move, lm, None, extra["meta"], extra["lq"])
        feat = rope_dismount_classifier.extract_dismount_features(post, move, lm, sig, extra["meta"])
        res = rope_dismount_classifier.classify_rope_dismount(cop_dismounts, feat, sig, extra["lq"])
        self.assertIsNotNone(res)
        self.assertEqual(res["element"]["name"], "Mayurphankhi")

        # 4. Mayurphankhi 1/2 Turn
        lm, post, move, extra = _make_synthetic_dismount_data(salto=False, turns=1, arch_straight=True)
        sig = judge_logic._extract_motion_signals(post, move, lm, None, extra["meta"], extra["lq"])
        feat = rope_dismount_classifier.extract_dismount_features(post, move, lm, sig, extra["meta"])
        res = rope_dismount_classifier.classify_rope_dismount(cop_dismounts, feat, sig, extra["lq"])
        self.assertIsNotNone(res)
        self.assertEqual(res["element"]["name"], "Mayurphankhi ½ Turn")

        # 5. Mayurphankhi Full Turn Dismount
        lm, post, move, extra = _make_synthetic_dismount_data(salto=False, turns=2, arch_straight=True)
        sig = judge_logic._extract_motion_signals(post, move, lm, None, extra["meta"], extra["lq"])
        feat = rope_dismount_classifier.extract_dismount_features(post, move, lm, sig, extra["meta"])
        res = rope_dismount_classifier.classify_rope_dismount(cop_dismounts, feat, sig, extra["lq"])
        self.assertIsNotNone(res)
        self.assertEqual(res["element"]["name"], "Mayurphankhi Full Turn Dismount")

        # 6. Frog Jump (tucked knees, non-salto, no turn)
        lm, post, move, extra = _make_synthetic_dismount_data(salto=False, turns=0, tuck_knees=True, arch_straight=False)
        sig = judge_logic._extract_motion_signals(post, move, lm, None, extra["meta"], extra["lq"])
        feat = rope_dismount_classifier.extract_dismount_features(post, move, lm, sig, extra["meta"])
        res = rope_dismount_classifier.classify_rope_dismount(cop_dismounts, feat, sig, extra["lq"])
        self.assertIsNotNone(res)
        self.assertEqual(res["element"]["name"], "Frog Jump")

    def test_abstains_on_mat_only_or_poor_visibility(self):
        cop_dismounts = cop_reference.get_elements("rope", "dismounts")

        # Mat-only clip (no descent trajectory) must NOT identify an element
        lm, post, move, extra = _make_synthetic_dismount_data(descent=False)
        sig = judge_logic._extract_motion_signals(post, move, lm, None, extra["meta"], extra["lq"])
        feat = rope_dismount_classifier.extract_dismount_features(post, move, lm, sig, extra["meta"])
        res = rope_dismount_classifier.classify_rope_dismount(cop_dismounts, feat, sig, extra["lq"])
        self.assertIsNone(res)

        # Poor visibility (< 0.50 landmark visibility) must return Unable to identify confidently
        lm_poor, post_poor, move_poor, extra_poor = _make_synthetic_dismount_data(
            salto=True, straddle=True, visibility=0.35
        )
        report, _ = judge_logic.build_judge_review(
            video_meta=extra_poor["meta"],
            element_results=[],
            posture_df=post_poor,
            movement_df=move_poor,
            landmarks_df=lm_poor,
            hold_report=None,
            cop_elements=cop_dismounts,
            landmark_quality=extra_poor["lq"],
        )
        self.assertEqual(report["identified_element"], judge_logic.UNABLE_TO_IDENTIFY)
        self.assertEqual(report_schema.validate_report_contract(report), [])

    def test_auto_detect_does_not_misclassify_inverted_upward_mount(self):
        # Multi-signal Auto Detect must route upward inverted movement (analysis_11) to Mount
        rdir = REPO_ROOT / "backend" / "analysis_outputs" / "analysis_11" / "research"
        rep_file = REPO_ROOT / "backend" / "analysis_outputs" / "analysis_11" / "judge_report.json"
        if not rep_file.exists():
            self.skipTest("analysis_11 research artifacts not present")

        j = json.loads(rep_file.read_text(encoding="utf-8"))
        lm = pd.read_csv(rdir / "pose_landmarks.csv")
        post = pd.read_csv(rdir / "posture_analysis.csv")
        move = pd.read_csv(rdir / "movement_features.csv")
        tm = json.loads((rdir / "technical_metrics.json").read_text(encoding="utf-8"))
        sig = judge_logic._extract_motion_signals(post, move, lm, tm.get("hold_stability"), j["video_metadata"], tm.get("landmark_quality"))
        action, auto, _ = judge_logic._resolve_action("auto", sig)
        self.assertTrue(auto)
        self.assertEqual(action, "mount")

    def test_real_rope_dismount_manual_and_auto_modes(self):
        dismount_video = REPO_ROOT / "backend" / "uploads" / "1796365672871-805784604.mp4"
        lm_csv = REPO_ROOT / "backend" / "analysis_outputs" / "analysis_15" / "research" / "pose_landmarks.csv"
        if not dismount_video.exists() or not lm_csv.exists():
            self.skipTest("Uploaded Rope dismount video or landmarks CSV not present")

        with tempfile.TemporaryDirectory() as tmp:
            # 1. Manual Dismount mode
            rep_manual, _ = pipeline.analyze_video(
                video_path=dismount_video,
                apparatus="rope",
                category="dismount",
                video_id="TEST_DISMOUNT_MANUAL",
                output_dir=Path(tmp) / "manual",
                reuse_landmarks_csv=lm_csv,
            )
            self.assertEqual(rep_manual["category"], "Dismount")
            self.assertFalse(rep_manual["category_detection"]["detected_automatically"])
            self.assertNotEqual(rep_manual["identified_element"], judge_logic.UNABLE_TO_IDENTIFY)
            self.assertEqual(rep_manual["identified_element"], "Bajrang ½ Turn, Front Salto")
            self.assertEqual(report_schema.validate_report_contract(rep_manual), [])
            jr_text = json.dumps(rep_manual["judge_report"]).lower()
            self.assertNotIn("landmark_index", jr_text)
            self.assertNotIn("mediapipe", jr_text)
            self.assertNotIn("_smoothed", jr_text)

            # 2. Auto Detect mode on Dismount video
            rep_auto, _ = pipeline.analyze_video(
                video_path=dismount_video,
                apparatus="rope",
                category="auto",
                video_id="TEST_DISMOUNT_AUTO",
                output_dir=Path(tmp) / "auto",
                reuse_landmarks_csv=lm_csv,
            )
            self.assertEqual(rep_auto["category"], "Dismount")
            self.assertTrue(rep_auto["category_detection"]["detected_automatically"])
            self.assertEqual(rep_auto["identified_element"], rep_manual["identified_element"])
            self.assertEqual(report_schema.validate_report_contract(rep_auto), [])

    def test_real_rope_mount_auto_and_manual_regression(self):
        mount_video = REPO_ROOT / "backend" / "uploads" / "1796312648127-504290087.mp4"
        lm_csv = REPO_ROOT / "backend" / "analysis_outputs" / "analysis_5_diagnostic" / "research" / "pose_landmarks.csv"
        if not mount_video.exists() or not lm_csv.exists():
            self.skipTest("Uploaded Rope mount video or landmarks CSV not present")

        with tempfile.TemporaryDirectory() as tmp:
            rep_auto, _ = pipeline.analyze_video(
                video_path=mount_video,
                apparatus="rope",
                category="auto",
                video_id="TEST_MOUNT_AUTO",
                output_dir=Path(tmp) / "mount_auto",
                reuse_landmarks_csv=lm_csv,
            )
            self.assertEqual(rep_auto["category"], "Mount")
            self.assertTrue(rep_auto["category_detection"]["detected_automatically"])
            self.assertEqual(rep_auto["identified_element"], "Jump & Catch")
            self.assertEqual(report_schema.validate_report_contract(rep_auto), [])


if __name__ == "__main__":
    unittest.main()
