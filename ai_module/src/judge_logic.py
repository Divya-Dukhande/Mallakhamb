"""
Explainable Judge-Oriented Reasoning Logic for Mallakhamb Video Review.

Produces:
1. A standardized, plain-language Judge Decision-Support Report (Sections A-J +
   MERN integration keys) with zero raw joint angles or landmark coordinates.
2. A compact `research_metrics` dictionary for technical MCA evaluation.

Design safeguards:
- Never replaces human judges or assigns scores/deductions.
- Never forces an element identification; returns "Unable to identify confidently"
  when 2D evidence is insufficient or ambiguous.
- Distinguishes normal movement variations (takeoff crouch, climbing steps,
  landing absorption) from possible execution faults.
- Maps every possible fault to an official MFI Code of Points criterion.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from cop_reference import get_elements, lookup_cop_fault_reference, match_element
from report_schema import SCHEMA_VERSION
from rope_dismount_classifier import classify_rope_dismount, extract_dismount_features


VISIBILITY_GOOD = 0.60
VISIBILITY_DIAGNOSTIC = 0.50
UNABLE_TO_IDENTIFY = "Unable to identify confidently"


def _format_ts(seconds: float | None) -> str:
    if seconds is None or not math.isfinite(seconds):
        return "0.00s"
    return f"{max(0.0, float(seconds)):.2f}s"


def _contiguous_runs(
    mask: pd.Series,
    timestamps: pd.Series,
    min_frames: int = 4,
    min_duration: float = 0.15,
    max_gap_frames: int = 2,
) -> list[dict[str, float]]:
    """Find sustained contiguous True intervals, bridging brief 1-2 frame detection drops."""
    if mask.empty:
        return []

    arr = mask.fillna(False).to_numpy(dtype=bool).copy()
    ts = timestamps.to_numpy(dtype=float)

    if max_gap_frames > 0 and len(arr) > max_gap_frames + 2:
        i = 0
        n = len(arr)
        while i < n:
            if arr[i]:
                j = i + 1
                while j < n and not arr[j] and (j - i - 1) <= max_gap_frames:
                    j += 1
                if j < n and arr[j] and (j - i - 1) > 0:
                    arr[i:j] = True
                i = j
            else:
                i += 1

    runs: list[dict[str, float]] = []
    start_idx: int | None = None
    for idx, val in enumerate(arr):
        if val and start_idx is None:
            start_idx = idx
        elif not val and start_idx is not None:
            end_idx = idx - 1
            count = end_idx - start_idx + 1
            dur = float(ts[end_idx] - ts[start_idx])
            if count >= min_frames and dur >= min_duration:
                runs.append(
                    {
                        "start": float(ts[start_idx]),
                        "end": float(ts[end_idx]),
                        "duration": dur,
                        "frames": int(count),
                    }
                )
            start_idx = None

    if start_idx is not None:
        end_idx = len(arr) - 1
        count = end_idx - start_idx + 1
        dur = float(ts[end_idx] - ts[start_idx])
        if count >= min_frames and dur >= min_duration:
            runs.append(
                {
                    "start": float(ts[start_idx]),
                    "end": float(ts[end_idx]),
                    "duration": dur,
                    "frames": int(count),
                }
            )

    return runs


def _describe_windows(runs: list[dict[str, float]], limit: int = 2) -> str:
    if not runs:
        return ""
    ordered = sorted(runs, key=lambda r: r["duration"], reverse=True)[:limit]
    ordered = sorted(ordered, key=lambda r: r["start"])
    return ", ".join(f"{_format_ts(r['start'])}–{_format_ts(r['end'])}" for r in ordered)


def _filter_runs_outside_windows(
    runs: list[dict[str, float]],
    excluded_windows: list[tuple[float, float]],
    min_remaining_duration: float = 0.25,
) -> list[dict[str, float]]:
    """Keep only intervals that are NOT merely inside normal excluded movement windows."""
    if not runs or not excluded_windows:
        return runs
    kept: list[dict[str, float]] = []
    for r in runs:
        s, e = r["start"], r["end"]
        overlap = 0.0
        for ex_s, ex_e in excluded_windows:
            ov = min(e, ex_e) - max(s, ex_s)
            if ov > 0:
                overlap += ov
        remaining = max(0.0, r["duration"] - overlap)
        if remaining >= min_remaining_duration:
            kept.append(r)
    return kept


def _extract_motion_signals(
    posture_df: pd.DataFrame,
    movement_df: pd.DataFrame,
    landmarks_df: pd.DataFrame | None,
    hold_report: dict[str, Any] | None,
    video_meta: dict[str, Any],
    landmark_quality: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute internal motion, inversion, rotation, straddle, landing, and posture signals."""
    df = movement_df.copy()
    if "timestamp_seconds" in df.columns:
        df["timestamp_seconds"] = pd.to_numeric(df["timestamp_seconds"], errors="coerce")
        df = df.dropna(subset=["timestamp_seconds"]).sort_values("timestamp_seconds").reset_index(drop=True)

    fps = float(video_meta.get("fps") or 30.0)
    total_video_frames = int(video_meta.get("total_frames") or len(df))
    detected_frames = len(df)
    video_duration = float(
        video_meta.get("duration_seconds")
        or (df["timestamp_seconds"].max() if not df.empty else 0.0)
    )
    detection_coverage = (
        float(landmark_quality["detection_coverage_ratio"])
        if landmark_quality
        else ((detected_frames / total_video_frames) if total_video_frames > 0 else 0.0)
    )

    if df.empty:
        return {
            "start_time": 0.0,
            "end_time": video_duration,
            "video_duration": video_duration,
            "fps": fps,
            "detection_coverage": detection_coverage,
            "mean_visibility": 0.0,
            "limb_low_ratio": 1.0,
            "valid_limb_ratio": 0.0,
            "both_limbs_visible_ratio": 0.0,
            "low_vis_runs": [],
            "gap_runs": [],
            "hip_range": 0.0,
            "vertical_rise": 0.0,
            "vertical_drop": 0.0,
            "net_vertical_shift": 0.0,
            "early_hip_y": 0.5,
            "late_hip_y": 0.5,
            "peak_height_time": None,
            "takeoff_time": None,
            "landing_time": None,
            "peak_speed_time": None,
            "inverted_runs": [],
            "straddle_runs": [],
            "inversion_pct": 0.0,
            "turn_events": 0,
            "hold_periods": [],
            "hold_stability_status": "insufficient_data",
            "knee_bend_runs": [],
            "elbow_bend_runs": [],
            "asym_runs": [],
            "lean_runs": [],
            "align_tilt_runs": [],
            "landing_observed": False,
            "landing_unstable": False,
            "landing_check_time": None,
            "missing_start_phase": True,
            "missing_end_phase": True,
            "knee_straight_ratio": 0.0,
            "median_speed": 0.0,
            "max_speed": 0.0,
        }

    ts = df["timestamp_seconds"]
    start_t = float(ts.iloc[0])
    end_t = float(ts.iloc[-1])

    inverted_runs: list[dict[str, float]] = []
    straddle_runs: list[dict[str, float]] = []
    inversion_pct = 0.0
    vertical_rise = 0.0
    vertical_drop = 0.0
    net_vertical_shift = 0.0
    early_hip_y = 0.5
    late_hip_y = 0.5
    hip_range = 0.0
    turn_events = 0
    peak_height_time: float | None = None
    takeoff_time: float | None = None
    landing_time: float | None = None

    if landmarks_df is not None and not landmarks_df.empty:
        lm = landmarks_df.copy()
        hips = (
            lm[lm["landmark_name"].isin(["LEFT_HIP", "RIGHT_HIP"])]
            .groupby("frame")[["x", "y", "visibility"]]
            .mean()
        )
        shoulders = (
            lm[lm["landmark_name"].isin(["LEFT_SHOULDER", "RIGHT_SHOULDER"])]
            .groupby("frame")[["x", "y", "visibility"]]
            .mean()
        )
        lsh = lm[lm["landmark_name"] == "LEFT_SHOULDER"].set_index("frame")[["x", "visibility"]]
        rsh = lm[lm["landmark_name"] == "RIGHT_SHOULDER"].set_index("frame")[["x", "visibility"]]
        lhip = lm[lm["landmark_name"] == "LEFT_HIP"].set_index("frame")[["x", "visibility"]]
        rhip = lm[lm["landmark_name"] == "RIGHT_HIP"].set_index("frame")[["x", "visibility"]]
        lank = lm[lm["landmark_name"] == "LEFT_ANKLE"].set_index("frame")[["x", "y", "visibility"]]
        rank = lm[lm["landmark_name"] == "RIGHT_ANKLE"].set_index("frame")[["x", "y", "visibility"]]

        core = (
            pd.DataFrame(index=df["frame"])
            .join(hips.rename(columns={"x": "hip_x", "y": "hip_y", "visibility": "hip_vis"}))
            .join(shoulders.rename(columns={"x": "sh_x", "y": "sh_y", "visibility": "sh_vis"}))
        )
        core["timestamp_seconds"] = df.set_index("frame")["timestamp_seconds"]
        core = core.dropna(subset=["timestamp_seconds"]).sort_values("timestamp_seconds")

        hip_y_smooth = core["hip_y"].rolling(5, center=True, min_periods=1).median()
        sh_y_smooth = core["sh_y"].rolling(5, center=True, min_periods=1).median()

        if hip_y_smooth.notna().sum() >= 5:
            hip_range = float(hip_y_smooth.max() - hip_y_smooth.min())
            min_idx = hip_y_smooth.idxmin()
            peak_height_time = float(core.loc[min_idx, "timestamp_seconds"])

            n = len(hip_y_smooth)
            early_hip_y = float(hip_y_smooth.iloc[: max(3, n // 6)].median())
            late_hip_y = float(hip_y_smooth.iloc[-max(3, n // 6) :].median())
            highest_y = float(hip_y_smooth.min())
            vertical_rise = max(0.0, early_hip_y - highest_y)
            vertical_drop = max(0.0, late_hip_y - highest_y)
            net_vertical_shift = early_hip_y - late_hip_y

            dy = hip_y_smooth.diff()
            dt = core["timestamp_seconds"].diff().replace(0, np.nan)
            vy = (dy / dt).rolling(3, center=True, min_periods=1).mean()
            if vy.notna().any():
                takeoff_time = float(core.loc[vy.idxmin(), "timestamp_seconds"])
                landing_time = float(core.loc[vy.idxmax(), "timestamp_seconds"])

        core_vis_ok = (core["hip_vis"] >= VISIBILITY_DIAGNOSTIC) & (core["sh_vis"] >= VISIBILITY_DIAGNOSTIC)
        inv_mask = (sh_y_smooth > (hip_y_smooth + 0.025)) & core_vis_ok
        if inv_mask.any():
            inversion_pct = float(inv_mask.mean() * 100.0)
            inverted_runs = _contiguous_runs(
                inv_mask.reset_index(drop=True),
                core["timestamp_seconds"].reset_index(drop=True),
                min_frames=max(3, int(round(fps * 0.12))),
                min_duration=0.12,
            )

        # Straddle-L detection: requires elevated hips, wide ankle separation, and ankles lifted near hip height
        straddle_df = pd.DataFrame(index=core.index)
        straddle_df["ankle_spread"] = (lank["x"] - rank["x"]).abs()
        straddle_df["ankle_mid_y"] = (lank["y"] + rank["y"]) / 2.0
        straddle_df["hip_width"] = (lhip["x"] - rhip["x"]).abs()
        straddle_df["elevated"] = hip_y_smooth < (early_hip_y - 0.06)
        straddle_df["vis_ok"] = (
            (lank["visibility"] >= VISIBILITY_GOOD)
            & (rank["visibility"] >= VISIBILITY_GOOD)
            & (lhip["visibility"] >= VISIBILITY_GOOD)
            & (rhip["visibility"] >= VISIBILITY_GOOD)
        )
        straddle_mask = (
            straddle_df["vis_ok"]
            & straddle_df["elevated"]
            & (straddle_df["hip_width"] > 0.06)
            & (straddle_df["ankle_spread"] > 0.32)
            & ((straddle_df["ankle_spread"] / straddle_df["hip_width"]) > 2.7)
            & (straddle_df["ankle_mid_y"] <= (hip_y_smooth + 0.02))
        )
        straddle_runs = _contiguous_runs(
            straddle_mask.reset_index(drop=True),
            core["timestamp_seconds"].reset_index(drop=True),
            min_frames=max(10, int(round(fps * 0.40))),
            min_duration=0.40,
        )

        # Turning signal: require sustained shoulder-facing flips (filter single-frame side jitter)
        facing = pd.DataFrame(index=core.index)
        facing["diff"] = (lsh["x"] - rsh["x"]).rolling(3, center=True, min_periods=1).median()
        facing["vis_ok"] = (lsh["visibility"] >= VISIBILITY_GOOD) & (rsh["visibility"] >= VISIBILITY_GOOD)
        valid_facing = facing[facing["vis_ok"] & (facing["diff"].abs() > 0.08)]["diff"]
        if len(valid_facing) >= 6:
            signs = (valid_facing > 0).astype(int)
            # Count flips only when opposite sign holds for >= 3 consecutive samples
            arr_s = signs.to_numpy()
            run_signs: list[int] = []
            cur, cnt = arr_s[0], 1
            for s in arr_s[1:]:
                if s == cur:
                    cnt += 1
                else:
                    if cnt >= 3:
                        run_signs.append(int(cur))
                    cur, cnt = s, 1
            if cnt >= 3:
                run_signs.append(int(cur))
            turn_events = sum(1 for i in range(1, len(run_signs)) if run_signs[i] != run_signs[i - 1])

    speed_series = pd.to_numeric(df.get("mean_joint_movement_speed"), errors="coerce")
    smooth_speed = speed_series.rolling(5, center=True, min_periods=1).median()
    peak_speed_time = float(df.loc[smooth_speed.idxmax(), "timestamp_seconds"]) if smooth_speed.notna().any() else None

    lk_ok = (df["left_knee_visibility"] >= VISIBILITY_GOOD) & (df["left_ankle_visibility"] >= VISIBILITY_GOOD) & (df["left_hip_visibility"] >= VISIBILITY_GOOD)
    rk_ok = (df["right_knee_visibility"] >= VISIBILITY_GOOD) & (df["right_ankle_visibility"] >= VISIBILITY_GOOD) & (df["right_hip_visibility"] >= VISIBILITY_GOOD)
    le_ok = (df["left_elbow_visibility"] >= VISIBILITY_GOOD) & (df["left_wrist_visibility"] >= VISIBILITY_GOOD) & (df["left_shoulder_visibility"] >= VISIBILITY_GOOD)
    re_ok = (df["right_elbow_visibility"] >= VISIBILITY_GOOD) & (df["right_wrist_visibility"] >= VISIBILITY_GOOD) & (df["right_shoulder_visibility"] >= VISIBILITY_GOOD)

    min_concern_frames = max(6, int(round(fps * 0.25)))
    knee_bend_mask = ((df["left_knee_angle_smoothed"] < 130) & lk_ok) | ((df["right_knee_angle_smoothed"] < 130) & rk_ok)
    knee_bend_runs = _contiguous_runs(knee_bend_mask, ts, min_frames=min_concern_frames, min_duration=0.25)

    elbow_bend_mask = ((df["left_elbow_angle_smoothed"] < 120) & le_ok) | ((df["right_elbow_angle_smoothed"] < 120) & re_ok)
    elbow_bend_runs = _contiguous_runs(elbow_bend_mask, ts, min_frames=min_concern_frames, min_duration=0.25)

    both_knees_ok = lk_ok & rk_ok
    both_elbows_ok = le_ok & re_ok
    knee_asym_mask = (df["knee_symmetry_difference"] > 38) & both_knees_ok
    elbow_asym_mask = (df["elbow_symmetry_difference"] > 42) & both_elbows_ok
    asym_runs = _contiguous_runs(knee_asym_mask | elbow_asym_mask, ts, min_frames=min_concern_frames, min_duration=0.25)

    sh_align_ok = (df["left_shoulder_visibility"] >= VISIBILITY_GOOD) & (df["right_shoulder_visibility"] >= VISIBILITY_GOOD)
    hip_align_ok = (df["left_hip_visibility"] >= VISIBILITY_GOOD) & (df["right_hip_visibility"] >= VISIBILITY_GOOD)
    torso_vert_col = "torso_vertical_angle_smoothed" if "torso_vertical_angle_smoothed" in df.columns else "torso_lean_smoothed"
    upright_mask = pd.to_numeric(df[torso_vert_col], errors="coerce").abs() < 68
    lean_mask = (pd.to_numeric(df[torso_vert_col], errors="coerce").abs() > 32) & upright_mask & sh_align_ok & hip_align_ok
    lean_runs = _contiguous_runs(lean_mask, ts, min_frames=min_concern_frames, min_duration=0.25)

    align_tilt_mask = (
        ((df["shoulder_alignment_deviation"] > 30) & sh_align_ok)
        | ((df["hip_alignment_deviation"] > 30) & hip_align_ok)
    ) & upright_mask
    align_tilt_runs = _contiguous_runs(align_tilt_mask, ts, min_frames=min_concern_frames, min_duration=0.25)

    # Frame detection gaps (pose lost for > 0.25s)
    gap_runs: list[dict[str, float]] = []
    if len(df) >= 2:
        dt_gaps = ts.diff()
        for idx in df.index[dt_gaps > 0.25]:
            if idx > 0:
                gap_runs.append(
                    {
                        "start": float(ts.iloc[idx - 1]),
                        "end": float(ts.iloc[idx]),
                        "duration": float(dt_gaps.iloc[idx]),
                    }
                )

    # Dismount landing inspection
    landing_observed = False
    landing_unstable = False
    landing_check_time: float | None = None
    if vertical_drop >= 0.14 and (late_hip_y >= 0.50 or (landing_time is not None and landing_time < end_t - 0.25)):
        landing_observed = True
        tail_start = max(landing_time or (end_t - 0.8), end_t - max(0.7, video_duration * 0.18))
        final_slice = df[df["timestamp_seconds"] >= tail_start]
        final_speeds = pd.to_numeric(final_slice.get("mean_joint_movement_speed"), errors="coerce").dropna()
        if len(final_speeds) >= 3 and float(final_speeds.median()) > 80.0:
            landing_unstable = True
            landing_check_time = float(final_slice["timestamp_seconds"].iloc[0])
        elif not final_slice.empty:
            landing_check_time = float(final_slice["timestamp_seconds"].iloc[0])

    # Missing start or end phases
    missing_start_phase = start_t > 0.45
    missing_end_phase = (video_duration - end_t) > 0.45 if video_duration > 0 else False

    vis_cols = [c for c in df.columns if c.endswith("_visibility")]
    mean_visibility = float(df[vis_cols].mean().mean()) if vis_cols else 0.0
    limb_vis_cols = [c for c in vis_cols if any(p in c for p in ("elbow", "wrist", "knee", "ankle"))]
    limb_low_ratio = float((df[limb_vis_cols] < VISIBILITY_DIAGNOSTIC).mean().mean()) if limb_vis_cols else 0.0

    frame_vis_mean = df[vis_cols].mean(axis=1) if vis_cols else pd.Series(dtype=float)
    low_vis_runs = (
        _contiguous_runs(
            frame_vis_mean < 0.68,
            ts,
            min_frames=max(4, int(round(fps * 0.15))),
            min_duration=0.15,
        )
        if not frame_vis_mean.empty
        else []
    )

    hold_periods: list[dict[str, Any]] = []
    if hold_report and hold_report.get("candidate_periods"):
        for p in hold_report["candidate_periods"]:
            hold_periods.append(
                {
                    "start": float(p["start_seconds"]),
                    "end": float(p["end_seconds"]),
                    "duration": float(p["duration_seconds"]),
                    "context": p.get("context", "mid_performance"),
                    "confidence": p.get("confidence", "low"),
                    "median_speed": p.get("median_joint_speed_deg_per_sec"),
                }
            )
    hold_periods.sort(key=lambda h: h["start"])

    valid_limb_mask = (lk_ok.astype(int) + rk_ok.astype(int) + le_ok.astype(int) + re_ok.astype(int)) >= 2
    valid_limb_ratio = float(valid_limb_mask.mean())
    both_limbs_visible_ratio = float((both_knees_ok | both_elbows_ok).mean())
    knee_straight_ratio = float(
        (((df["left_knee_angle_smoothed"] >= 145) | ~lk_ok) & ((df["right_knee_angle_smoothed"] >= 145) | ~rk_ok)).mean()
    )

    return {
        "start_time": start_t,
        "end_time": end_t,
        "video_duration": video_duration,
        "fps": fps,
        "detection_coverage": detection_coverage,
        "mean_visibility": mean_visibility,
        "limb_low_ratio": limb_low_ratio,
        "valid_limb_ratio": valid_limb_ratio,
        "both_limbs_visible_ratio": both_limbs_visible_ratio,
        "low_vis_runs": low_vis_runs,
        "gap_runs": gap_runs,
        "hip_range": hip_range,
        "vertical_rise": vertical_rise,
        "vertical_drop": vertical_drop,
        "net_vertical_shift": net_vertical_shift,
        "early_hip_y": early_hip_y,
        "late_hip_y": late_hip_y,
        "peak_height_time": peak_height_time,
        "takeoff_time": takeoff_time,
        "landing_time": landing_time,
        "peak_speed_time": peak_speed_time,
        "inverted_runs": inverted_runs,
        "straddle_runs": straddle_runs,
        "inversion_pct": inversion_pct,
        "turn_events": turn_events,
        "hold_periods": hold_periods,
        "hold_stability_status": (hold_report or {}).get("reliability", {}).get("status", "insufficient_data"),
        "knee_bend_runs": knee_bend_runs,
        "elbow_bend_runs": elbow_bend_runs,
        "asym_runs": asym_runs,
        "lean_runs": lean_runs,
        "align_tilt_runs": align_tilt_runs,
        "landing_observed": landing_observed,
        "landing_unstable": landing_unstable,
        "landing_check_time": landing_check_time,
        "missing_start_phase": missing_start_phase,
        "missing_end_phase": missing_end_phase,
        "knee_straight_ratio": knee_straight_ratio,
        "median_speed": float(smooth_speed.median()) if smooth_speed.notna().any() else 0.0,
        "max_speed": float(smooth_speed.max()) if smooth_speed.notna().any() else 0.0,
    }


def _resolve_action(requested_action: str, signals: dict[str, Any]) -> tuple[str, bool, str]:
    """Resolve 'auto' into 'mount' or 'dismount' using multi-signal trajectory evidence."""
    req = requested_action.strip().lower()
    if req in ("mount", "dismount"):
        return req, False, f"Category '{req.title()}' was specified in video metadata/request."

    mount_score = 0.0
    dismount_score = 0.0
    reasons: list[str] = []

    shift = float(signals.get("net_vertical_shift", 0.0))
    rise = float(signals.get("vertical_rise", 0.0))
    drop = float(signals.get("vertical_drop", 0.0))
    early_y = float(signals.get("early_hip_y", 0.5))
    late_y = float(signals.get("late_hip_y", 0.5))
    inv_pct = float(signals.get("inversion_pct", 0.0))
    landing_obs = bool(signals.get("landing_observed", False))

    if shift <= -0.10:
        dismount_score += 2.5
        reasons.append("overall downward trajectory from apparatus toward the mat")
    elif shift <= -0.04:
        dismount_score += 1.0
    elif shift >= 0.10:
        mount_score += 2.5
        reasons.append("overall upward progression onto the apparatus")
    elif shift >= 0.04:
        mount_score += 1.0

    if drop >= rise + 0.08:
        dismount_score += 2.0
        reasons.append("dominant vertical descent")
    elif rise >= drop + 0.08:
        mount_score += 2.0
        reasons.append("dominant vertical ascent")

    if landing_obs:
        dismount_score += 2.0
        reasons.append("visible mat landing phase")

    if early_y < 0.52 and late_y >= 0.58:
        dismount_score += 1.5
    elif early_y >= 0.58 and late_y < 0.52:
        mount_score += 1.5

    # Inversion is a supporting cue only; never overrides clear upward mount ascent
    if inv_pct >= 12.0:
        dismount_score += 1.0
        if dismount_score > mount_score:
            reasons.append("inverted release/flight phase")

    if dismount_score > mount_score and dismount_score >= 2.5:
        detail = ", ".join(reasons[:3]) if reasons else "descending trajectory and landing pattern"
        return (
            "dismount",
            True,
            f"Auto-detected Dismount from multi-signal movement evidence ({detail}).",
        )

    detail = ", ".join(reasons[:3]) if reasons else "upward movement onto the apparatus"
    return (
        "mount",
        True,
        f"Auto-detected Mount from multi-signal movement evidence ({detail}).",
    )


def _collect_visual_evidence(
    action: str,
    signals: dict[str, Any],
    apparatus: str = "Rope",
    dismount_features: dict[str, Any] | None = None,
) -> list[str]:
    app_word = apparatus.strip().lower() or "rope"
    evidence: list[str] = []
    if action == "mount":
        if signals["vertical_rise"] >= 0.12 or signals["hip_range"] >= 0.18:
            evidence.append(f"Upward movement onto the {app_word} apparatus is visible.")
        if signals["video_duration"] >= 5.0 and signals["vertical_rise"] >= 0.22:
            evidence.append("Multi-stage climbing progression is visible across the clip.")
    else:
        if signals["vertical_drop"] >= 0.14 or signals["hip_range"] >= 0.20:
            evidence.append(f"Release from the {app_word} and downward descent toward the mat is visible.")
        if dismount_features and dismount_features.get("pre_release_inverted_ratio", 0.0) >= 0.20:
            evidence.append("Athlete began in an elevated inverted wrap/hold on the apparatus before release.")
        if signals["inverted_runs"]:
            evidence.append(
                f"Upside-down (inverted) flight or body rotation is visible around {_describe_windows(signals['inverted_runs'], limit=1)}."
            )
        if dismount_features and dismount_features.get("salto_detected"):
            evidence.append("Complete aerial salto rotation was observed during the descent phase.")
        if dismount_features and dismount_features.get("landing_observed"):
            evidence.append("Mat landing and upright stabilization at the end of the descent were visible.")

    effective_turns = max(
        int(signals["turn_events"]),
        int((dismount_features or {}).get("dismount_turn_events", 0)),
    )
    if effective_turns >= 1:
        evidence.append("Body turning or rotational orientation change is visible.")
    if signals["straddle_runs"]:
        evidence.append(
            f"Elevated wide-leg straddle position is visible around {_describe_windows(signals['straddle_runs'], limit=1)}."
        )
    mid_holds = [h for h in signals["hold_periods"] if h["context"] == "mid_performance"]
    if mid_holds:
        longest = max(mid_holds, key=lambda h: h["duration"])
        evidence.append(
            f"Brief steady position observed around {_format_ts(longest['start'])}–{_format_ts(longest['end'])}."
        )
    return evidence


def _infer_cautious_rope_candidate(
    apparatus: str,
    action: str,
    cop_elements: list[dict[str, Any]],
    signals: dict[str, Any],
    landmark_quality: dict[str, Any] | None,
    dismount_features: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """
    Attempt cautious, non-forced element identification for Rope mounts (preserved
    unchanged) and delegate Rope dismounts to the dedicated Dismount classifier.
    """
    if apparatus.strip().lower() != "rope":
        return None

    if landmark_quality and not landmark_quality.get("sufficient_for_element_id", False):
        return None
    if signals["detection_coverage"] < 0.65 or signals["mean_visibility"] < 0.70:
        if action == "mount":
            return None

    def find_el(substr: str) -> dict[str, Any] | None:
        s = substr.lower()
        return next((e for e in cop_elements if s in e["name"].lower()), None)

    if action == "mount":
        has_climb = signals["video_duration"] >= 5.0 and signals["vertical_rise"] >= 0.22
        has_straddle = len(signals["straddle_runs"]) >= 1
        has_turn = signals["turn_events"] >= 1
        has_jump = signals["vertical_rise"] >= 0.12

        if has_jump and has_straddle and has_turn and not has_climb:
            return {"element": find_el("½ turn straddle"), "confidence": "moderate_evidence"}
        if has_jump and has_straddle and not has_climb:
            return {"element": find_el("jump to straddle l hold"), "confidence": "moderate_evidence"}
        if has_climb:
            return {"element": find_el("shidi climb") or find_el("simple climb"), "confidence": "low_tentative"}
        # Notice: do NOT force Full Turn Catch vs Jump & Catch if turn count is ambiguous!
        if has_jump and signals["turn_events"] >= 2 and signals["inversion_pct"] < 15.0:
            return {"element": find_el("full turn catch"), "confidence": "low_tentative"}
        if has_jump and signals["turn_events"] == 0 and not has_straddle:
            return {"element": find_el("jump & catch"), "confidence": "moderate_evidence"}
        return None

    if action == "dismount" and dismount_features is not None:
        return classify_rope_dismount(
            cop_elements=cop_elements,
            features=dismount_features,
            signals=signals,
            landmark_quality=landmark_quality,
        )

    return None


def _build_element_identification(
    apparatus: str,
    action: str,
    action_auto: bool,
    observed_movement: str,
    element_results: list[dict[str, Any]],
    cop_elements: list[dict[str, Any]],
    signals: dict[str, Any],
    landmark_quality: dict[str, Any] | None,
    dismount_features: dict[str, Any] | None = None,
) -> dict[str, Any]:
    app_label = apparatus.strip().title()
    action_label = "Mount" if action == "mount" else "Dismount"
    action_type_str = f"{app_label} {action_label}" + (" (Auto-Detected)" if action_auto else "")

    matched_elements = [e for e in element_results if e.get("reference_match")]
    all_matched = len(element_results) > 0 and len(matched_elements) == len(element_results)
    evidence_notes = _collect_visual_evidence(
        action,
        signals,
        apparatus=apparatus,
        dismount_features=dismount_features,
    )

    tracking_ok = (
        signals["detection_coverage"] >= 0.55
        and signals["mean_visibility"] >= 0.65
        and len(evidence_notes) >= 1
    )

    if all_matched:
        official_names = [e["official_element"] for e in matched_elements]
        categories = [e["difficulty_category"] for e in matched_elements if e.get("difficulty_category")]
        pages = sorted({str(e["cop_page"]) for e in matched_elements if e.get("cop_page")})
        combined_name = " + ".join(official_names)
        lower_name = combined_name.lower()

        missing_expected: list[str] = []
        if "turn" in lower_name and signals["turn_events"] < 1:
            missing_expected.append("expected body turning motion was not clearly captured")
        if "salto" in lower_name and not signals["inverted_runs"]:
            missing_expected.append("expected inverted salto phase was not clearly captured")
        if "straddle" in lower_name and not signals["straddle_runs"]:
            missing_expected.append("clear elevated straddle-L position could not be confirmed in 2D view")

        if tracking_ok and not missing_expected:
            return {
                "identified_element": combined_name,
                "confidence": "declared_supported",
                "cop_difficulty_category": " / ".join(categories) if categories else None,
                "cop_page": ", ".join(pages) if pages else None,
                "action_type": action_type_str,
                "visual_evidence": evidence_notes,
                "uncertainty_note": "Confirmed against declared Code of Points label; human judge confirmation is still required.",
                "explanation": (
                    f"The observed motion aligns with the specified MFI Code of Points skill '{combined_name}'. "
                    "Final confirmation remains with the human judge."
                ),
                "matched_cop_records": matched_elements,
            }

        reason = (
            "; ".join(missing_expected)
            if missing_expected
            else "pose visibility was too limited to verify all phases automatically"
        )
        return {
            "identified_element": combined_name,
            "confidence": "declared_unconfirmed",
            "cop_difficulty_category": " / ".join(categories) if categories else None,
            "cop_page": ", ".join(pages) if pages else None,
            "action_type": action_type_str,
            "visual_evidence": evidence_notes or ["Limited pose tracking across key movement frames."],
            "uncertainty_note": f"Specified skill could not be fully confirmed from 2D video alone ({reason}).",
            "explanation": (
                f"The specified skill is '{combined_name}', but automated analysis could not confirm all expected "
                f"movement phases ({reason}). Direct judge review is required."
            ),
            "matched_cop_records": matched_elements,
        }

    # Unlabeled or unverified candidate: try cautious evidence-based match without forcing
    inferred = _infer_cautious_rope_candidate(
        apparatus,
        action,
        cop_elements,
        signals,
        landmark_quality,
        dismount_features=dismount_features,
    )
    if inferred and inferred["element"] is not None:
        el = inferred["element"]
        merged_evidence = list(dict.fromkeys(evidence_notes + list(inferred.get("evidence") or [])))
        runner_up = inferred.get("runner_up")
        uncertainty_note = (
            "Suggested from 2D movement patterns; fine grip and exact Code of Points variation must be confirmed by the judge."
        )
        if runner_up:
            uncertainty_note += f" Also verify against closely related variation '{runner_up}'."
        return {
            "identified_element": el["name"],
            "confidence": inferred["confidence"],
            "cop_difficulty_category": el["category"],
            "cop_page": str(el["cop_page"]),
            "action_type": action_type_str,
            "visual_evidence": merged_evidence,
            "uncertainty_note": uncertainty_note,
            "explanation": (
                f"Based on visible motion cues, this performance resembles '{el['name']}' "
                f"(MFI Code of Points Category {el['category']}, p. {el['cop_page']}). "
                "Human judge confirmation is required."
            ),
            "matched_cop_records": [
                {
                    "candidate": el["name"],
                    "reference_match": True,
                    "official_element": el["name"],
                    "difficulty_category": el["category"],
                    "cop_page": el["cop_page"],
                }
            ],
        }

    # Honest uncertainty fallback
    preliminary = (
        observed_movement
        if observed_movement and observed_movement.lower() not in ("not specified", "unverified", "unknown", "auto", "nan", "")
        else None
    )
    if preliminary:
        uncertainty_detail = (
            f"Dataset/input note mentions '{preliminary}', which does not match an exact official MFI Code of Points entry."
        )
    elif apparatus.strip().lower() == "pole":
        uncertainty_detail = (
            "Pole Mallakhamb element classification is currently experimental; single-camera 2D pose evidence cannot reliably identify Pole Code of Points elements without human judge review."
        )
    else:
        uncertainty_detail = (
            "Single-camera 2D pose evidence cannot reliably distinguish between similar Code of Points elements."
        )
    return {
        "identified_element": UNABLE_TO_IDENTIFY,
        "confidence": "unable_to_identify",
        "cop_difficulty_category": None,
        "cop_page": None,
        "action_type": action_type_str,
        "visual_evidence": evidence_notes or [f"Video shows a {app_label.lower()} {action_label.lower()} movement sequence."],
        "uncertainty_note": uncertainty_detail,
        "explanation": (
            f"{UNABLE_TO_IDENTIFY}. {uncertainty_detail} "
            "The human judge should select the official element from the MFI Code of Points."
        ),
        "matched_cop_records": [],
    }


def _build_positive_observations(action: str, signals: dict[str, Any], filtered_fault_runs: dict[str, list]) -> list[str]:
    """Generate 'What Went Well' strictly from supported video evidence."""
    positives: list[str] = []
    if signals["valid_limb_ratio"] >= 0.65:
        if not filtered_fault_runs["knee"] and signals["knee_straight_ratio"] >= 0.78:
            positives.append("Legs appeared generally straight and controlled across the clearly visible parts of the skill.")
        if not filtered_fault_runs["asym"] and signals["both_limbs_visible_ratio"] >= 0.50:
            positives.append("Left and right sides appeared balanced and coordinated in visible frames.")

    if not filtered_fault_runs["tilt"] and signals["detection_coverage"] >= 0.75:
        positives.append("Body posture and alignment remained controlled during upright phases.")

    if signals["detection_coverage"] >= 0.80 and not signals["gap_runs"]:
        positives.append("Movement progressed smoothly and continuously without abrupt tracking interruptions.")

    mid_holds = [h for h in signals["hold_periods"] if h["context"] == "mid_performance" and h["confidence"] == "moderate"]
    if mid_holds:
        h = max(mid_holds, key=lambda x: x["duration"])
        positives.append(
            f"Athlete demonstrated a steady body position between {_format_ts(h['start'])} and {_format_ts(h['end'])}."
        )

    if action == "dismount" and signals["landing_observed"] and not signals["landing_unstable"]:
        positives.append("Dismount finish appeared controlled on landing without excessive late-clip movement.")

    if not positives:
        positives.append(
            "The athlete completed visible portions of the sequence; limited visibility prevented confirming additional positive form traits automatically."
        )
    return positives


def _build_body_position_section(
    signals: dict[str, Any],
    filtered_fault_runs: dict[str, list],
    apparatus: str = "Rope",
) -> dict[str, Any]:
    """Section D: Body Position and Alignment in plain language (no angles/coordinates)."""
    app_word = apparatus.strip().lower() or "rope"
    obs: list[str] = []
    if signals["valid_limb_ratio"] < 0.55:
        return {
            "status": "Partially Assessable",
            "summary": "Arms or legs were hidden in many frames, limiting automated posture assessment.",
            "observations": [
                "Body posture could only be partially observed because limbs were frequently occluded or outside clear view."
            ],
        }

    if filtered_fault_runs["knee"]:
        obs.append(
            f"Noticeable knee bending was visible around {_describe_windows(filtered_fault_runs['knee'])}, outside normal takeoff/landing bending."
        )
    elif signals["knee_straight_ratio"] >= 0.78:
        obs.append("Legs remained mostly extended during clearly visible airborne and support moments.")
    else:
        obs.append("Knee extension varied naturally as the athlete transitioned between phases.")

    if signals["elbow_bend_runs"]:
        obs.append(
            f"Arm flexion was visible around {_describe_windows(signals['elbow_bend_runs'])} (common during {app_word} pulls, grips, or catches)."
        )
    else:
        obs.append("Arms remained largely extended through visible portions of the movement.")

    if filtered_fault_runs["asym"]:
        obs.append(
            f"Left and right limbs appeared noticeably uneven around {_describe_windows(filtered_fault_runs['asym'])}."
        )
    else:
        obs.append("Left and right body symmetry appeared generally balanced when both sides were visible.")

    if signals["inverted_runs"]:
        obs.append(
            f"An upside-down (inverted) body orientation was clearly observed around {_describe_windows(signals['inverted_runs'], limit=1)}."
        )

    status = (
        "Attention Recommended"
        if (filtered_fault_runs["knee"] or filtered_fault_runs["asym"] or filtered_fault_runs["tilt"])
        else "Controlled in Visible Frames"
    )
    return {
        "status": status,
        "summary": " ".join(obs[:2]),
        "observations": obs,
    }


def _build_movement_control_section(
    action: str,
    signals: dict[str, Any],
    apparatus: str = "Rope",
) -> dict[str, Any]:
    """Section E: Movement Control and Balance."""
    app_word = apparatus.strip().lower() or "rope"
    obs: list[str] = []
    interruptions: list[dict[str, Any]] = []

    if action == "mount":
        if signals["vertical_rise"] >= 0.12 or signals["hip_range"] >= 0.18:
            obs.append(f"Clear upward movement onto the {app_word} was observed.")
        else:
            obs.append("Movement stayed within a compact vertical range.")
    else:
        if signals["vertical_drop"] >= 0.14:
            obs.append("Release from the apparatus and downward descent toward the mat were tracked.")
        else:
            obs.append("Partial dismount movement was visible, though full vertical descent was limited in frame.")

    if signals["turn_events"] >= 1:
        obs.append("Controlled rotational or turning movement occurred during the sequence.")

    if signals["peak_speed_time"] is not None:
        obs.append(f"Peak movement pace occurred around {_format_ts(signals['peak_speed_time'])}.")

    if signals["gap_runs"]:
        for g in signals["gap_runs"][:3]:
            interruptions.append(
                {
                    "timestamp_seconds": round(g["start"], 2),
                    "time_window": f"{_format_ts(g['start'])}–{_format_ts(g['end'])}",
                    "reason": "Pose tracking was briefly interrupted (fast motion or occlusion).",
                }
            )
        obs.append(
            f"Tracking experienced brief visual interruptions around {_describe_windows(signals['gap_runs'], limit=2)}."
        )
    else:
        obs.append("Movement continuity remained trackable across the captured sequence.")

    if action == "dismount" and signals["landing_unstable"]:
        obs.append(
            f"Continued movement persisted near the landing phase ({_format_ts(signals['landing_check_time'])} onward), suggesting possible balance adjustment."
        )
        status = "Check Balance / Landing Control"
    elif interruptions:
        status = "Trackable with Brief Interruptions"
    else:
        status = "Smooth and Controlled"

    return {
        "status": status,
        "summary": " ".join(obs[:2]),
        "observations": obs,
        "interruptions_detected": interruptions,
    }


def _build_hold_section(signals: dict[str, Any]) -> dict[str, Any]:
    """Section F: Hold Analysis (strictly distinguishing preparation/landing from apparatus holds)."""
    mid_holds = [h for h in signals["hold_periods"] if h["context"] == "mid_performance"]
    start_holds = [h for h in signals["hold_periods"] if h["context"] == "start_of_clip"]

    candidate_holds: list[dict[str, Any]] = []
    for h in mid_holds:
        candidate_holds.append(
            {
                "start_seconds": round(h["start"], 2),
                "end_seconds": round(h["end"], 2),
                "start_label": _format_ts(h["start"]),
                "end_label": _format_ts(h["end"]),
                "duration_seconds": round(h["duration"], 2),
                "context": "mid_performance_possible_hold",
                "stability_description": "Body and limb movement remained low and relatively steady during this interval.",
                "confidence": h["confidence"],
                "human_verification_required": True,
            }
        )

    limitations = [
        "Low movement in 2D video does not by itself verify an official Mallakhamb hold or grip control.",
        "Judges must confirm whether a hold was required and held for the official Code of Points duration.",
    ]

    if candidate_holds:
        windows = ", ".join(f"{c['start_label']}–{c['end_label']} (~{c['duration_seconds']:.2f}s)" for c in candidate_holds[:2])
        return {
            "status": "Possible Hold Observed",
            "summary": f"A steady mid-skill interval was observed around {windows}. Human verification is required to confirm whether this qualifies as an official hold.",
            "candidate_holds": candidate_holds,
            "limitations": limitations,
        }

    if signals["hold_stability_status"] == "insufficient_data" and signals["valid_limb_ratio"] < 0.65:
        return {
            "status": "Uncertain Due to Visibility",
            "summary": "Too many limb landmarks were hidden to reliably confirm or rule out a brief hold.",
            "candidate_holds": [],
            "limitations": limitations,
        }

    if start_holds:
        return {
            "status": "Pre-Skill Stillness Only (No Apparatus Hold)",
            "summary": "The athlete stood steady briefly before initiating the skill; no sustained mid-skill apparatus hold was detected.",
            "candidate_holds": [],
            "limitations": limitations,
        }

    return {
        "status": "No Sustained Mid-Skill Hold Detected",
        "summary": "The movement progressed continuously without a sustained stationary apparatus hold.",
        "candidate_holds": [],
        "limitations": limitations,
    }


def _build_possible_faults(
    action: str,
    signals: dict[str, Any],
    filtered_fault_runs: dict[str, list],
    landmark_quality: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """
    Section G: Possible Execution Faults.
    Every entry is framed as a possible observation for human review and mapped
    to a Code of Points criterion and related minor-deduction rule.
    """
    faults: list[dict[str, Any]] = []
    evidence_quality = (landmark_quality or {}).get("quality_tier", "fair")
    if evidence_quality == "insufficient":
        return []

    def add_fault(
        idx: int,
        title: str,
        description: str,
        ts: float,
        window: str,
        cop_key: str,
        explanation: str,
        confidence: str = "moderate",
    ) -> None:
        faults.append(
            {
                "fault_id": f"FAULT_{idx:02d}",
                "title": title,
                "description": description,
                "timestamp_seconds": round(ts, 2),
                "timestamp_label": _format_ts(ts),
                "time_window": window,
                "cop_reference": lookup_cop_fault_reference(cop_key),
                "visual_evidence_explanation": explanation,
                "evidence_image_path": None,
                "evidence_quality": evidence_quality,
                "confidence": confidence,
                "human_verification_required": True,
            }
        )

    if filtered_fault_runs["knee"]:
        r = max(filtered_fault_runs["knee"], key=lambda x: x["duration"])
        win = _describe_windows(filtered_fault_runs["knee"])
        add_fault(
            len(faults) + 1,
            "Possible Knee Bending",
            f"Knees appeared noticeably bent during {win} outside normal takeoff or landing phases.",
            r["start"],
            win,
            "knee_bending",
            "Sustained knee flexion was detected when both legs were visible away from takeoff/landing crouch. Judges should verify if straight legs were required for this element.",
            confidence="moderate" if evidence_quality in ("good", "fair") else "low",
        )

    if filtered_fault_runs["asym"]:
        r = max(filtered_fault_runs["asym"], key=lambda x: x["duration"])
        win = _describe_windows(filtered_fault_runs["asym"])
        add_fault(
            len(faults) + 1,
            "Possible Uneven Limb Alignment / Separation",
            f"Left and right arms or legs appeared uneven around {win}.",
            r["start"],
            win,
            "limb_asymmetry",
            "Left and right limbs showed sustained asymmetry while clearly visible. Verify whether symmetrical leg/arm position was expected (e.g., not an alternating climb).",
            confidence="moderate" if evidence_quality in ("good", "fair") else "low",
        )

    if filtered_fault_runs["tilt"]:
        r = max(filtered_fault_runs["tilt"], key=lambda x: x["duration"])
        win = _describe_windows(filtered_fault_runs["tilt"])
        add_fault(
            len(faults) + 1,
            "Possible Body Posture / Alignment Tilt",
            f"Shoulders or hips tilted noticeably during an upright phase around {win}.",
            r["start"],
            win,
            "body_alignment_tilt",
            "Lateral tilt between shoulders or hips was observed during upright positioning. Verify whether body alignment remained controlled.",
            confidence="low" if evidence_quality == "limited" else "moderate",
        )

    if action == "dismount" and signals["landing_unstable"] and signals["landing_check_time"] is not None:
        win = f"{_format_ts(signals['landing_check_time'])}–{_format_ts(signals['end_time'])}"
        add_fault(
            len(faults) + 1,
            "Possible Landing Unsteadiness",
            f"Continued movement or balance adjustment was visible near the end of the dismount ({win}).",
            signals["landing_check_time"],
            win,
            "landing_instability",
            "Body movement remained elevated during the final landing segment, suggesting a possible step or balance correction on the mat.",
            confidence="moderate",
        )

    return faults


def _build_completion_and_landing(action: str, signals: dict[str, Any]) -> dict[str, Any]:
    """Section H: Completion and Landing (dismounts only; never invents off-camera events)."""
    if action != "dismount":
        return {
            "applicable": False,
            "status": "Not Applicable (Mount)",
            "summary": "Landing completion review applies to dismount elements. Mount ended on or near the apparatus.",
            "visible_completion_confirmed": True,
            "timestamp_seconds": round(signals["end_time"], 2),
            "limitations": [],
        }

    limitations: list[str] = []
    if signals["missing_end_phase"]:
        limitations.append("Tracking ended slightly before the end of the video; check final frames directly.")

    if not signals["landing_observed"]:
        return {
            "applicable": True,
            "status": "Landing Not Fully Visible",
            "summary": "A full landing and post-landing stance could not be confirmed within the recorded clip.",
            "visible_completion_confirmed": False,
            "timestamp_seconds": None,
            "limitations": limitations + ["The video may end before landing settles or the lower body left frame."],
        }

    if signals["landing_unstable"]:
        return {
            "applicable": True,
            "status": "Possible Unsteadiness on Landing",
            "summary": f"Descent completed, but noticeable movement continued from {_format_ts(signals['landing_check_time'])}. Judge should inspect mat contact and balance.",
            "visible_completion_confirmed": True,
            "timestamp_seconds": round(signals["landing_check_time"] or signals["end_time"], 2),
            "limitations": limitations,
        }

    return {
        "applicable": True,
        "status": "Controlled Visible Landing",
        "summary": "Athlete descended from the apparatus and appeared steady at the end of the recorded clip.",
        "visible_completion_confirmed": True,
        "timestamp_seconds": round(signals["landing_check_time"] or signals["end_time"], 2),
        "limitations": limitations,
    }


def _build_quality_and_limitations(
    signals: dict[str, Any],
    landmark_quality: dict[str, Any] | None,
    validation_result: dict[str, Any] | None,
) -> dict[str, Any]:
    """Section I: Video Quality and Assessment Limitations."""
    issues: list[str] = []
    if validation_result and validation_result.get("warnings"):
        issues.extend(validation_result["warnings"])
    if landmark_quality and landmark_quality.get("limitations"):
        issues.extend(landmark_quality["limitations"])

    if signals["missing_start_phase"]:
        issues.append("Early frames had missing pose detections; opening preparation may be partially missing.")
    if signals["missing_end_phase"]:
        issues.append("Final frames had missing pose detections; closing stance/landing may be partially missing.")
    if signals["low_vis_runs"]:
        issues.append(
            f"Some limbs were temporarily obscured around {_describe_windows(signals['low_vis_runs'])}."
        )

    tier = (landmark_quality or {}).get("quality_tier", "fair")
    sufficient = tier in ("good", "fair", "limited") and signals["detection_coverage"] >= 0.45
    clarity_map = {
        "good": "Good — Athlete Clearly Visible",
        "fair": "Fair — Minor Occlusions Present",
        "limited": "Limited — Direct Judge Viewing Required",
        "insufficient": "Insufficient — Automated Assessment Restricted",
    }

    standard_limits = [
        "Single-camera 2D video cannot measure depth, hand-grip firmness, toe pointing, or palm stretch.",
        "Automated findings are decision-support observations only; official rules and scoring belong strictly to human judges.",
    ]

    return {
        "clarity_status": clarity_map.get(tier, "Fair — Minor Occlusions Present"),
        "sufficient_for_assessment": sufficient,
        "issues_detected": issues,
        "limitations": issues + standard_limits,
    }


def _build_timestamps(
    action: str,
    signals: dict[str, Any],
    faults: list[dict[str, Any]],
    apparatus: str = "Rope",
    dismount_features: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    app_word = apparatus.strip().lower() or "rope"
    moments: list[dict[str, Any]] = [
        {
            "key": "opening",
            "timestamp_seconds": round(signals["start_time"], 2),
            "timestamp_label": _format_ts(signals["start_time"]),
            "title": "Sequence Start",
            "description": (
                f"Opening stance before mounting the {app_word}."
                if action == "mount"
                else f"Athlete positioned on the {app_word} prior to dismount."
            ),
            "category": "phase",
            "evidence_image_path": None,
        }
    ]

    if action == "mount" and signals["takeoff_time"] is not None:
        moments.append(
            {
                "key": "takeoff",
                "timestamp_seconds": round(signals["takeoff_time"], 2),
                "timestamp_label": _format_ts(signals["takeoff_time"]),
                "title": "Upward Motion / Takeoff",
                "description": f"Athlete initiates upward movement onto the {app_word}.",
                "category": "phase",
                "evidence_image_path": None,
            }
        )
    elif action == "dismount" and signals["peak_height_time"] is not None:
        moments.append(
            {
                "key": "peak_release",
                "timestamp_seconds": round(signals["peak_height_time"], 2),
                "timestamp_label": _format_ts(signals["peak_height_time"]),
                "title": "Release / Peak Height",
                "description": "Highest visible body position before descent.",
                "category": "phase",
                "evidence_image_path": None,
            }
        )
        if dismount_features and dismount_features.get("turn_timestamps"):
            turn_t = float(dismount_features["turn_timestamps"][0])
            if abs(turn_t - float(signals["peak_height_time"])) >= 0.25:
                moments.append(
                    {
                        "key": "dismount_turn",
                        "timestamp_seconds": round(turn_t, 2),
                        "timestamp_label": _format_ts(turn_t),
                        "title": "Rotational / Turn Phase",
                        "description": "Body turning orientation change observed during dismount transition.",
                        "category": "phase",
                        "evidence_image_path": None,
                    }
                )
        if (
            dismount_features
            and dismount_features.get("landing_observed")
            and dismount_features.get("landing_arrival_time") is not None
            and abs(float(dismount_features["landing_arrival_time"]) - float(signals["end_time"])) >= 0.45
        ):
            land_t = float(dismount_features["landing_arrival_time"])
            moments.append(
                {
                    "key": "mat_landing",
                    "timestamp_seconds": round(land_t, 2),
                    "timestamp_label": _format_ts(land_t),
                    "title": "Mat Landing Contact",
                    "description": "Athlete completes downward descent and contacts the landing mat.",
                    "category": "phase",
                    "evidence_image_path": None,
                }
            )

    if signals["inverted_runs"]:
        inv = max(signals["inverted_runs"], key=lambda r: r["duration"])
        moments.append(
            {
                "key": "inverted_phase",
                "timestamp_seconds": round(inv["start"], 2),
                "timestamp_label": _format_ts(inv["start"]),
                "title": "Inverted Phase",
                "description": f"Upside-down body phase observed ({_format_ts(inv['start'])}–{_format_ts(inv['end'])}).",
                "category": "phase",
                "evidence_image_path": None,
            }
        )

    for h in [hp for hp in signals["hold_periods"] if hp["context"] == "mid_performance"][:1]:
        moments.append(
            {
                "key": "possible_hold",
                "timestamp_seconds": round(h["start"], 2),
                "timestamp_label": _format_ts(h["start"]),
                "title": "Possible Steady Hold",
                "description": f"Steady position observed ({_format_ts(h['start'])}–{_format_ts(h['end'])}, ~{h['duration']:.2f}s).",
                "category": "hold",
                "evidence_image_path": None,
            }
        )

    for f in faults:
        moments.append(
            {
                "key": f["fault_id"].lower(),
                "timestamp_seconds": f["timestamp_seconds"],
                "timestamp_label": f["timestamp_label"],
                "title": f["title"],
                "description": f["description"],
                "category": "fault",
                "evidence_image_path": f["evidence_image_path"],
            }
        )

    moments.append(
        {
            "key": "finish",
            "timestamp_seconds": round(signals["end_time"], 2),
            "timestamp_label": _format_ts(signals["end_time"]),
            "title": "Landing & Finish" if action == "dismount" else "End of Sequence",
            "description": "Final visible position in the recorded clip.",
            "category": "phase",
            "evidence_image_path": None,
        }
    )

    moments.sort(key=lambda m: m["timestamp_seconds"])
    return moments


def build_judge_review(
    video_meta: dict[str, Any],
    element_results: list[dict[str, Any]],
    posture_df: pd.DataFrame,
    movement_df: pd.DataFrame,
    landmarks_df: pd.DataFrame | None = None,
    hold_report: dict[str, Any] | None = None,
    cop_elements: list[dict[str, Any]] | None = None,
    landmark_quality: dict[str, Any] | None = None,
    validation_result: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """
    Build the standardized MERN-ready Judge Decision-Support JSON report (Sections A-J)
    and compact technical `research_metrics`.
    """
    video_id = str(video_meta["video_id"])
    apparatus = str(video_meta.get("apparatus") or "Rope").strip().title()
    requested_action = str(video_meta.get("action") or "auto").strip().lower()
    observed_movement = str(video_meta.get("observed_movement") or "Unknown")
    cop_candidate = str(video_meta.get("cop_candidate") or "Unverified")

    signals = _extract_motion_signals(
        posture_df=posture_df,
        movement_df=movement_df,
        landmarks_df=landmarks_df,
        hold_report=hold_report,
        video_meta=video_meta,
        landmark_quality=landmark_quality,
    )

    action, action_auto, action_rationale = _resolve_action(requested_action, signals)

    # Refresh CoP elements if action was auto-resolved and caller supplied combined list
    filtered_cop_elements = cop_elements or []
    if action_auto:
        try:
            filtered_cop_elements = get_elements(apparatus.lower(), action)
        except Exception:
            filtered_cop_elements = cop_elements or []

    dismount_features: dict[str, Any] | None = None
    if apparatus.lower() == "rope" and action == "dismount":
        dismount_features = extract_dismount_features(
            posture_df=posture_df,
            movement_df=movement_df,
            landmarks_df=landmarks_df,
            signals=signals,
            video_meta=video_meta,
        )

    identification = _build_element_identification(
        apparatus=apparatus,
        action=action,
        action_auto=action_auto,
        observed_movement=observed_movement,
        element_results=element_results,
        cop_elements=filtered_cop_elements,
        signals=signals,
        landmark_quality=landmark_quality,
        dismount_features=dismount_features,
    )

    # Context-aware exclusions so normal movement mechanics are not treated as faults
    excluded_windows: list[tuple[float, float]] = []
    if signals["takeoff_time"] is not None and action == "mount":
        excluded_windows.append((0.0, min(signals["takeoff_time"] + 0.20, signals["start_time"] + 0.80)))
    if signals["landing_time"] is not None and action == "dismount":
        excluded_windows.append((max(0.0, signals["landing_time"] - 0.15), signals["landing_time"] + 0.35))

    # Climbing mounts naturally alternate knees and arms
    is_climbing_mount = (
        action == "mount"
        and (
            "climb" in identification["identified_element"].lower()
            or (signals["video_duration"] >= 5.0 and signals["vertical_rise"] >= 0.22)
        )
    )

    filtered_fault_runs = {
        "knee": (
            []
            if is_climbing_mount
            else _filter_runs_outside_windows(signals["knee_bend_runs"], excluded_windows, min_remaining_duration=0.30)
        ),
        "asym": (
            []
            if is_climbing_mount
            else _filter_runs_outside_windows(signals["asym_runs"], excluded_windows, min_remaining_duration=0.30)
        ),
        "tilt": _filter_runs_outside_windows(signals["align_tilt_runs"], excluded_windows, min_remaining_duration=0.30),
    }

    what_went_well = _build_positive_observations(action, signals, filtered_fault_runs)
    body_section = _build_body_position_section(signals, filtered_fault_runs, apparatus=apparatus)
    movement_section = _build_movement_control_section(action, signals, apparatus=apparatus)
    hold_section = _build_hold_section(signals)
    possible_faults = _build_possible_faults(action, signals, filtered_fault_runs, landmark_quality)
    completion_section = _build_completion_and_landing(action, signals)
    quality_section = _build_quality_and_limitations(signals, landmark_quality, validation_result)
    timestamps = _build_timestamps(
        action,
        signals,
        possible_faults,
        apparatus=apparatus,
        dismount_features=dismount_features,
    )

    # Overall assessment status
    if not quality_section["sufficient_for_assessment"]:
        overall_status = "limited_video_evidence"
        processing_status = "completed_with_limitations"
    elif (
        possible_faults
        or identification["confidence"] in ("unable_to_identify", "declared_unconfirmed", "low_tentative")
        or quality_section["issues_detected"]
    ):
        overall_status = "closer_judge_review_recommended"
        processing_status = "completed_with_limitations" if quality_section["issues_detected"] else "completed"
    else:
        overall_status = "ready_for_routine_review"
        processing_status = "completed"

    # Section J: Overall Performance Summary
    areas_attention: list[str] = []
    if identification["confidence"] in ("unable_to_identify", "declared_unconfirmed"):
        areas_attention.append("Confirm the official MFI Code of Points element name manually.")
    if quality_section["issues_detected"]:
        areas_attention.append("Review frames where visibility or camera framing limited pose tracking.")
    if action == "dismount" and not completion_section["visible_completion_confirmed"]:
        areas_attention.append("Verify final landing completion directly from the video.")

    fault_review_list = [
        f"{f['title']} at {f['timestamp_label']} ({f['cop_reference']['criterion']})"
        for f in possible_faults
    ]

    checklist = [
        "Confirm the official element name and difficulty category against the MFI Code of Points.",
        "Verify whether any flagged posture or landing observations reflect actual technical faults or intentional element mechanics.",
        "Confirm final execution quality and assign any official scores/deductions strictly through human judging.",
    ]

    dur_label = _format_ts(signals["video_duration"])
    cat_label = "Mount" if action == "mount" else "Dismount"
    summary_para = (
        f"This {dur_label} {apparatus} {cat_label.lower()} clip "
        + (
            f"was identified as {identification['identified_element']} ({identification['confidence'].replace('_', ' ')}). "
            if identification["identified_element"] != UNABLE_TO_IDENTIFY
            else "could not be matched confidently to a single Code of Points element from 2D video alone. "
        )
        + f"{what_went_well[0]} "
        + (
            f"{len(possible_faults)} possible execution observation(s) were flagged for human judge verification."
            if possible_faults
            else "No sustained execution faults stood out in clearly visible frames, though direct judge verification remains required."
        )
    )

    overall_summary = {
        "summary_paragraph": summary_para,
        "what_went_well": what_went_well,
        "areas_needing_attention": areas_attention,
        "possible_faults_requiring_review": fault_review_list,
        "judge_verification_checklist": checklist,
    }

    # Collect unique CoP references
    cop_references: list[dict[str, Any]] = []
    for rec in identification.get("matched_cop_records", []):
        if rec.get("reference_match"):
            cop_references.append(
                {
                    "type": "element",
                    "name": rec["official_element"],
                    "difficulty_category": rec.get("difficulty_category"),
                    "cop_page": rec.get("cop_page"),
                }
            )
    seen_rules: set[str] = set()
    for f in possible_faults:
        ref = f["cop_reference"]
        key = f"{ref['criterion']}::{ref['related_rule']}"
        if key not in seen_rules:
            seen_rules.add(key)
            cop_references.append({"type": "execution_rule", **ref})

    judge_report = {
        "A_performance_overview": {
            "video_name": str(video_meta.get("filename") or ""),
            "apparatus": apparatus,
            "category": cat_label,
            "identified_element": identification["identified_element"],
            "identification_confidence": identification["confidence"],
            "overall_assessment_status": overall_status,
            "duration_label": dur_label,
        },
        "B_element_identification": {
            "identified_element": identification["identified_element"],
            "confidence": identification["confidence"],
            "cop_difficulty_category": identification["cop_difficulty_category"],
            "cop_page": identification["cop_page"],
            "action_type": identification["action_type"],
            "visual_evidence": identification["visual_evidence"],
            "uncertainty_note": identification["uncertainty_note"],
            "explanation": identification["explanation"],
        },
        "C_what_went_well": what_went_well,
        "D_body_position_and_alignment": body_section,
        "E_movement_control_and_balance": movement_section,
        "F_hold_analysis": hold_section,
        "G_possible_execution_faults": possible_faults,
        "H_completion_and_landing": completion_section,
        "I_video_quality_and_limitations": quality_section,
        "J_overall_performance_summary": overall_summary,
    }

    standard_report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "processing_status": processing_status,
        "error_message": None,
        "video_metadata": {
            "video_id": video_id,
            "filename": str(video_meta.get("filename") or ""),
            "width": int(video_meta.get("width") or 0),
            "height": int(video_meta.get("height") or 0),
            "orientation": str(video_meta.get("orientation") or "unknown"),
            "fps": round(signals["fps"], 3),
            "total_frames": int(video_meta.get("total_frames") or len(posture_df)),
            "duration_seconds": round(signals["video_duration"], 3),
            "duration_label": dur_label,
            "file_size_bytes": int(video_meta.get("file_size_bytes") or 0),
            "validation_status": str((validation_result or {}).get("status") or "valid"),
            "validation_warnings": list((validation_result or {}).get("warnings") or []),
        },
        "apparatus": apparatus,
        "category": cat_label,
        "category_detection": {
            "detected_automatically": action_auto,
            "confidence": "moderate" if action_auto else "high",
            "rationale": action_rationale,
        },
        "identified_element": identification["identified_element"],
        "identification_confidence": identification["confidence"],
        "overall_assessment_status": overall_status,
        "judge_report": judge_report,
        "positive_observations": what_went_well,
        "posture_observations": body_section["observations"],
        "movement_and_balance_observations": movement_section["observations"],
        "hold_observations": hold_section,
        "possible_faults": possible_faults,
        "timestamps": timestamps,
        "cop_references": cop_references,
        "evidence_paths": {
            "annotated_video_path": video_meta.get("annotated_video_path"),
            "evidence_images": [],
            "research_dir": video_meta.get("research_dir"),
        },
        "video_quality_limitations": quality_section["limitations"],
        "overall_summary": overall_summary,
        "human_verification_requirements": {
            "human_judge_has_final_authority": True,
            "ai_assigns_scores_or_deductions": False,
            "review_priority": overall_status,
            "items_to_verify": checklist,
            "decision": {
                "status": "Pending",
                "confirmed_element": None,
                "comments": None,
            },
        },
    }

    research_metrics = {
        "video_id": video_id,
        "apparatus": apparatus.lower(),
        "action": action,
        "cop_candidate": cop_candidate,
        "identified_element": identification["identified_element"],
        "identification_confidence": identification["confidence"],
        "reference_match": bool(identification["matched_cop_records"]),
        "duration_seconds": round(signals["video_duration"], 3),
        "fps": round(signals["fps"], 2),
        "orientation": str(video_meta.get("orientation") or "unknown"),
        "detection_coverage_ratio": round(signals["detection_coverage"], 3),
        "mean_landmark_visibility": round(signals["mean_visibility"], 3),
        "valid_limb_frame_ratio": round(signals["valid_limb_ratio"], 3),
        "quality_tier": (landmark_quality or {}).get("quality_tier", "unknown"),
        "hip_vertical_range_norm": round(signals["hip_range"], 3),
        "inversion_frame_pct": round(signals["inversion_pct"], 2),
        "turn_events": signals["turn_events"],
        "straddle_windows_detected": len(signals["straddle_runs"]),
        "hold_periods_detected": len(hold_section["candidate_holds"]),
        "hold_stability_module_status": signals["hold_stability_status"],
        "possible_faults_flagged": len(possible_faults),
        "overall_assessment_status": overall_status,
    }

    return standard_report, research_metrics
