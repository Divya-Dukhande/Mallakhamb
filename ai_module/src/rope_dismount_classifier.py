"""
Separate Rope Mallakhamb Dismount Element Identification Module.

Classifies individual MFI Code of Points (Nov 2022, p. 50) Rope Dismount
elements using multi-phase 2D biomechanical and temporal evidence:
  1. Pre-release apparatus hold / wrap phase (elevation, inversion, leg asymmetry)
  2. Release & aerial flight phase (salto torso sweep, knee tuck/straddle/extension,
     arm extension, scale-normalized shoulder/hip turning reversals, vertical drop)
  3. Mat landing & completion phase (arrival deceleration, upright stabilization)

Design safeguards:
- Strictly separated from the Rope Mount classifier (`_infer_cautious_rope_candidate`).
- Never assigns an element from mat landing alone or without release/flight evidence.
- Never invents labels or confidence scores; falls back to `None` ("Unable to identify
  confidently") when landmark quality is weak, descent evidence is missing, or
  competing CoP variations cannot be separated in 2D view.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

VISIBILITY_GOOD = 0.60
VISIBILITY_DIAGNOSTIC = 0.50


def _circular_unwrap_sweep_deg(angles_deg: pd.Series) -> float:
    """Compute net cumulative angular sweep (degrees) on a [-180, 180] torso_lean series."""
    vals = pd.to_numeric(angles_deg, errors="coerce").dropna().to_numpy(dtype=float)
    if len(vals) < 4:
        return 0.0
    rad = np.deg2rad(vals)
    unwrapped = np.unwrap(rad)
    total_abs_change = float(np.sum(np.abs(np.diff(unwrapped))))
    return round(float(np.rad2deg(total_abs_change)), 1)


def _count_scale_aware_turns(
    landmarks_df: pd.DataFrame | None,
    frames_index: pd.Index | list[int],
    fps: float = 30.0,
) -> tuple[int, list[float]]:
    """
    Count sustained left/right shoulder facing reversals normalized by apparent body
    torso scale so wide-shot competition clips (smaller pixel shoulder width) are
    detected accurately without counting 1-2 frame jitter.
    """
    if landmarks_df is None or landmarks_df.empty or len(frames_index) < 6:
        return 0, []

    lm = landmarks_df[landmarks_df["frame"].isin(frames_index)].copy()
    if lm.empty:
        return 0, []

    lsh = lm[lm["landmark_name"] == "LEFT_SHOULDER"].set_index("frame")[["x", "y", "visibility"]]
    rsh = lm[lm["landmark_name"] == "RIGHT_SHOULDER"].set_index("frame")[["x", "y", "visibility"]]
    hips = (
        lm[lm["landmark_name"].isin(["LEFT_HIP", "RIGHT_HIP"])]
        .groupby("frame")[["x", "y", "visibility"]]
        .mean()
    )
    sh_mid = (
        lm[lm["landmark_name"].isin(["LEFT_SHOULDER", "RIGHT_SHOULDER"])]
        .groupby("frame")[["x", "y", "visibility"]]
        .mean()
    )

    f_df = pd.DataFrame(index=sorted(set(frames_index)))
    f_df["dx"] = (lsh["x"] - rsh["x"]).rolling(3, center=True, min_periods=1).median()
    f_df["vis_ok"] = (lsh["visibility"] >= VISIBILITY_DIAGNOSTIC) & (rsh["visibility"] >= VISIBILITY_DIAGNOSTIC)
    f_df["torso_len"] = np.hypot(sh_mid["x"] - hips["x"], sh_mid["y"] - hips["y"]).median()
    if "timestamp_ms" in lm.columns:
        ts_map = lm.groupby("frame")["timestamp_ms"].first() / 1000.0
        f_df["t"] = ts_map
    else:
        f_df["t"] = np.arange(len(f_df), dtype=float) / 30.0

    # Adaptive threshold: at least 0.035 normalized units or 25% of median torso length
    torso_ref = float(f_df["torso_len"].median()) if f_df["torso_len"].notna().any() else 0.14
    min_dx = max(0.032, min(0.08, 0.24 * torso_ref))

    valid = f_df[f_df["vis_ok"] & (f_df["dx"].abs() >= min_dx)].dropna(subset=["dx"])
    if len(valid) < 6:
        return 0, []

    signs = (valid["dx"] > 0).astype(int).to_numpy()
    times = valid["t"].to_numpy(dtype=float)

    min_run = max(4, int(round(fps * 0.12)))
    run_signs: list[tuple[int, float]] = []
    cur, cnt, start_t = int(signs[0]), 1, float(times[0])
    for s, t in zip(signs[1:], times[1:]):
        s_int = int(s)
        if s_int == cur:
            cnt += 1
        else:
            if cnt >= min_run:
                run_signs.append((cur, start_t))
            cur, cnt, start_t = s_int, 1, float(t)
    if cnt >= min_run:
        run_signs.append((cur, start_t))

    turn_timestamps = [
        round(run_signs[i][1], 2)
        for i in range(1, len(run_signs))
        if run_signs[i][0] != run_signs[i - 1][0]
    ]
    return len(turn_timestamps), turn_timestamps


def extract_dismount_features(
    posture_df: pd.DataFrame,
    movement_df: pd.DataFrame,
    landmarks_df: pd.DataFrame | None,
    signals: dict[str, Any],
    video_meta: dict[str, Any],
) -> dict[str, Any]:
    """
    Extract temporal-phase biomechanical features tailored to Rope Dismounts:
    pre-release position/wrap, release-to-mat flight kinematics, salto sweep,
    leg/arm configuration, turning reversals, and landing stability.
    """
    empty_features = {
        "has_sufficient_frames": False,
        "descent_confirmed": False,
        "flight_duration": 0.0,
        "release_time": None,
        "landing_arrival_time": None,
        "pre_release_elevated": False,
        "pre_release_inverted_ratio": 0.0,
        "pre_release_knee_asym": 0.0,
        "pre_release_hip_y": float(signals.get("early_hip_y", 0.5)),
        "flight_inversion_ratio": 0.0,
        "flight_torso_sweep_deg": 0.0,
        "salto_detected": False,
        "flight_tuck_ratio": 0.0,
        "flight_straight_ratio": 0.0,
        "flight_straddle_ratio": 0.0,
        "max_flight_ankle_spread_norm": 0.0,
        "flight_arm_extended_ratio": 0.0,
        "dismount_turn_events": int(signals.get("turn_events", 0)),
        "turn_timestamps": [],
        "landing_observed": bool(signals.get("landing_observed", False)),
        "landing_upright_ratio": 0.0,
        "landing_unstable": bool(signals.get("landing_unstable", False)),
        "vertical_drop": float(signals.get("vertical_drop", 0.0)),
        "vertical_rise": float(signals.get("vertical_rise", 0.0)),
        "net_vertical_shift": float(signals.get("net_vertical_shift", 0.0)),
    }

    if movement_df is None or movement_df.empty or landmarks_df is None or landmarks_df.empty:
        return empty_features

    df = movement_df.copy()
    df["timestamp_seconds"] = pd.to_numeric(df["timestamp_seconds"], errors="coerce")
    df = df.dropna(subset=["timestamp_seconds"]).sort_values("timestamp_seconds").reset_index(drop=True)
    if len(df) < 12:
        return empty_features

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
    lhip = lm[lm["landmark_name"] == "LEFT_HIP"].set_index("frame")[["x", "visibility"]]
    rhip = lm[lm["landmark_name"] == "RIGHT_HIP"].set_index("frame")[["x", "visibility"]]
    lank = lm[lm["landmark_name"] == "LEFT_ANKLE"].set_index("frame")[["x", "y", "visibility"]]
    rank = lm[lm["landmark_name"] == "RIGHT_ANKLE"].set_index("frame")[["x", "y", "visibility"]]

    merged = df.set_index("frame").join(
        hips.rename(columns={"x": "hip_x", "y": "hip_y", "visibility": "hip_vis"})
    ).join(
        shoulders.rename(columns={"x": "sh_x", "y": "sh_y", "visibility": "sh_vis"})
    )
    merged["ankle_spread"] = (lank["x"] - rank["x"]).abs()
    merged["hip_width"] = (lhip["x"] - rhip["x"]).abs()
    merged["ank_vis_ok"] = (lank["visibility"] >= VISIBILITY_DIAGNOSTIC) & (rank["visibility"] >= VISIBILITY_DIAGNOSTIC)
    merged["hip_y_smooth"] = merged["hip_y"].rolling(5, center=True, min_periods=1).median()
    merged["sh_y_smooth"] = merged["sh_y"].rolling(5, center=True, min_periods=1).median()

    hip_y = merged["hip_y_smooth"].dropna()
    if len(hip_y) < 10:
        return empty_features

    # Locate descent / landing arrival: where hips settle near late mat height
    late_slice = merged.iloc[-max(4, len(merged) // 5):]
    late_hip_y = float(late_slice["hip_y_smooth"].median())
    highest_idx = hip_y.idxmin()
    highest_y = float(hip_y.loc[highest_idx])
    highest_t = float(merged.loc[highest_idx, "timestamp_seconds"])
    vertical_drop = max(0.0, late_hip_y - highest_y)

    # Find release time (start of final main descent or peak before drop) and landing arrival
    descent_df = merged.loc[highest_idx:]
    arrival_rows = descent_df[descent_df["hip_y_smooth"] >= (highest_y + 0.72 * max(vertical_drop, 0.01))]
    if not arrival_rows.empty and vertical_drop >= 0.12:
        landing_arrival_t = float(arrival_rows["timestamp_seconds"].iloc[0])
    else:
        landing_arrival_t = float(merged["timestamp_seconds"].iloc[-1])

    # Pre-release starts from clip start up to just before peak/release
    start_t = float(merged["timestamp_seconds"].iloc[0])
    end_t = float(merged["timestamp_seconds"].iloc[-1])
    release_t = max(start_t + 0.25, min(highest_t, landing_arrival_t - 0.35))
    if highest_t <= start_t + 0.35:
        # Clip begins right at release
        release_t = start_t

    pre_df = merged[merged["timestamp_seconds"] <= release_t]
    flight_df = merged[
        (merged["timestamp_seconds"] >= max(start_t, release_t - 0.30))
        & (merged["timestamp_seconds"] <= landing_arrival_t)
    ]
    if len(flight_df) < 5:
        flight_df = merged[merged["timestamp_seconds"] <= landing_arrival_t]
    land_df = merged[merged["timestamp_seconds"] >= landing_arrival_t]

    # Pre-release traits
    pre_hip_y = float(pre_df["hip_y_smooth"].median()) if not pre_df.empty else float(signals.get("early_hip_y", 0.5))
    pre_elevated = pre_hip_y < 0.58
    pre_inv_mask = (
        (pre_df["sh_y_smooth"] > pre_df["hip_y_smooth"] + 0.02)
        & (pre_df["hip_vis"] >= VISIBILITY_DIAGNOSTIC)
        & (pre_df["sh_vis"] >= VISIBILITY_DIAGNOSTIC)
    )
    pre_inv_ratio = float(pre_inv_mask.mean()) if not pre_df.empty else 0.0
    pre_knee_asym = float(
        pd.to_numeric(pre_df.get("knee_symmetry_difference"), errors="coerce").median() or 0.0
    ) if not pre_df.empty else 0.0

    # Flight traits
    flight_inv_mask = (
        (flight_df["sh_y_smooth"] > flight_df["hip_y_smooth"] + 0.02)
        & (flight_df["hip_vis"] >= VISIBILITY_DIAGNOSTIC)
        & (flight_df["sh_vis"] >= VISIBILITY_DIAGNOSTIC)
    )
    flight_inv_ratio = float(flight_inv_mask.mean()) if not flight_df.empty else 0.0
    torso_col = "torso_lean_smoothed" if "torso_lean_smoothed" in flight_df.columns else "torso_lean"
    flight_sweep = _circular_unwrap_sweep_deg(flight_df[torso_col]) if torso_col in flight_df.columns else 0.0

    # Salto requires inverted phase AND substantial circular torso rotation (not just hanging upside down)
    salto_detected = (
        (flight_inv_ratio >= 0.12 or len(signals.get("inverted_runs", [])) >= 1)
        and flight_sweep >= 145.0
    )

    # Leg tuck vs straight vs straddle during flight
    lk = pd.to_numeric(flight_df.get("left_knee_angle_smoothed"), errors="coerce")
    rk = pd.to_numeric(flight_df.get("right_knee_angle_smoothed"), errors="coerce")
    lk_ok = pd.to_numeric(flight_df.get("left_knee_visibility"), errors="coerce") >= VISIBILITY_DIAGNOSTIC
    rk_ok = pd.to_numeric(flight_df.get("right_knee_visibility"), errors="coerce") >= VISIBILITY_DIAGNOSTIC
    min_knee = pd.concat([lk.where(lk_ok), rk.where(rk_ok)], axis=1).min(axis=1)
    max_knee = pd.concat([lk.where(lk_ok), rk.where(rk_ok)], axis=1).max(axis=1)

    valid_knee = min_knee.dropna()
    flight_tuck_ratio = float((valid_knee < 125.0).mean()) if len(valid_knee) >= 3 else 0.0
    flight_straight_ratio = float((max_knee.dropna() >= 145.0).mean()) if len(max_knee.dropna()) >= 3 else 0.0

    straddle_flight = flight_df[
        flight_df["ank_vis_ok"]
        & (flight_df["hip_width"] > 0.04)
    ]
    if len(straddle_flight) >= 3:
        spread_ratio = straddle_flight["ankle_spread"] / straddle_flight["hip_width"]
        flight_straddle_ratio = float(
            ((straddle_flight["ankle_spread"] > 0.28) & (spread_ratio > 2.4)).mean()
        )
        max_ankle_spread_norm = float(spread_ratio.max())
    else:
        flight_straddle_ratio = 0.0
        max_ankle_spread_norm = 0.0

    # Arm extension during flight
    le = pd.to_numeric(flight_df.get("left_elbow_angle_smoothed"), errors="coerce")
    re = pd.to_numeric(flight_df.get("right_elbow_angle_smoothed"), errors="coerce")
    valid_elbow = pd.concat([le, re], axis=1).mean(axis=1).dropna()
    flight_arm_ext_ratio = float((valid_elbow >= 145.0).mean()) if len(valid_elbow) >= 3 else 0.0

    # Scale-normalized turning reversals strictly before mat landing (avoid counting post-landing repositioning)
    fps = float(video_meta.get("fps") or 30.0)
    active_df = merged[merged["timestamp_seconds"] < landing_arrival_t]
    turn_frames = list(active_df.index) if len(active_df) >= 8 else list(flight_df.index)
    scale_turns, turn_timestamps = _count_scale_aware_turns(landmarks_df, turn_frames, fps=fps)
    dismount_turns = scale_turns

    # Landing upright check
    torso_vert_col = "torso_vertical_angle_smoothed" if "torso_vertical_angle_smoothed" in land_df.columns else "torso_lean_smoothed"
    land_vert = pd.to_numeric(land_df.get(torso_vert_col), errors="coerce").abs().dropna()
    landing_upright_ratio = float((land_vert < 40.0).mean()) if len(land_vert) >= 2 else 0.0

    descent_confirmed = (
        vertical_drop >= 0.14
        and (
            bool(signals.get("landing_observed", False))
            or late_hip_y >= 0.55
        )
    )
    flight_duration = round(max(0.0, landing_arrival_t - release_t), 2)

    return {
        "has_sufficient_frames": True,
        "descent_confirmed": descent_confirmed,
        "flight_duration": flight_duration,
        "release_time": round(release_t, 2),
        "landing_arrival_time": round(landing_arrival_t, 2),
        "pre_release_elevated": pre_elevated,
        "pre_release_inverted_ratio": round(pre_inv_ratio, 3),
        "pre_release_knee_asym": round(pre_knee_asym, 1),
        "pre_release_hip_y": round(pre_hip_y, 3),
        "flight_inversion_ratio": round(flight_inv_ratio, 3),
        "flight_torso_sweep_deg": flight_sweep,
        "salto_detected": salto_detected,
        "flight_tuck_ratio": round(flight_tuck_ratio, 3),
        "flight_straight_ratio": round(flight_straight_ratio, 3),
        "flight_straddle_ratio": round(flight_straddle_ratio, 3),
        "max_flight_ankle_spread_norm": round(max_ankle_spread_norm, 2),
        "flight_arm_extended_ratio": round(flight_arm_ext_ratio, 3),
        "dismount_turn_events": dismount_turns,
        "turn_timestamps": turn_timestamps,
        "landing_observed": bool(signals.get("landing_observed", False)),
        "landing_upright_ratio": round(landing_upright_ratio, 3),
        "landing_unstable": bool(signals.get("landing_unstable", False)),
        "vertical_drop": round(vertical_drop, 3),
        "vertical_rise": round(float(signals.get("vertical_rise", 0.0)), 3),
        "net_vertical_shift": round(float(signals.get("net_vertical_shift", 0.0)), 3),
        "clip_end_time": round(end_t, 2),
    }


def _find_cop_element(cop_elements: list[dict[str, Any]], keyword: str) -> dict[str, Any] | None:
    kw = keyword.lower()
    return next((e for e in cop_elements if kw in str(e.get("name", "")).lower()), None)


def classify_rope_dismount(
    cop_elements: list[dict[str, Any]],
    features: dict[str, Any],
    signals: dict[str, Any],
    landmark_quality: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """
    Identify an individual official Rope Dismount Code of Points element from
    extracted multi-phase kinematics. Returns `None` when evidence is weak,
    incomplete, or genuinely ambiguous across distinct CoP elements.
    """
    if not features.get("has_sufficient_frames"):
        return None
    if landmark_quality and not landmark_quality.get("sufficient_for_element_id", False):
        return None
    if signals.get("detection_coverage", 0.0) < 0.55 or signals.get("mean_visibility", 0.0) < 0.65:
        return None

    # Never assign an element solely because an athlete is standing/landing on the mat:
    # require genuine release/descent trajectory and temporal flight duration.
    if not features.get("descent_confirmed") or features.get("vertical_drop", 0.0) < 0.14:
        return None
    if features.get("flight_duration", 0.0) < 0.25:
        return None

    salto = bool(features["salto_detected"])
    turns = int(features["dismount_turn_events"])
    straddle = float(features["flight_straddle_ratio"])
    tuck = float(features["flight_tuck_ratio"])
    straight = float(features["flight_straight_ratio"])
    arm_ext = float(features["flight_arm_extended_ratio"])
    pre_inv = float(features["pre_release_inverted_ratio"])
    pre_asym = float(features["pre_release_knee_asym"])
    pre_elev = bool(features["pre_release_elevated"])
    has_straddle_runs = len(signals.get("straddle_runs", [])) >= 1

    candidates: list[dict[str, Any]] = []

    if salto:
        # Family 1: Inverted Salto Rope Dismounts (Cat C)
        if has_straddle_runs or straddle >= 0.22:
            el = _find_cop_element(cop_elements, "straddle back salto")
            if el:
                score = 0.70 + 0.18 * min(1.0, straddle * 2.0) + (0.08 if turns == 0 else -0.15)
                candidates.append({
                    "element": el,
                    "score": score,
                    "evidence": [
                        f"Aerial salto rotation with wide elevated straddle leg separation during descent."
                    ],
                })

        if pre_inv >= 0.20 and turns >= 1:
            el = _find_cop_element(cop_elements, "bajrang ½ turn")
            if el:
                score = (
                    0.68
                    + 0.15 * min(1.0, pre_inv)
                    + 0.12 * min(1.0, turns / 2.0)
                    + (0.05 if features["landing_observed"] else 0.0)
                )
                candidates.append({
                    "element": el,
                    "score": score,
                    "evidence": [
                        f"Inverted pre-release hold on the rope (until ~{features['release_time']:.2f}s) followed by body turning ({turns} facing reversal(s)) and aerial salto into mat landing."
                    ],
                })

        if pre_elev and (pre_asym >= 22.0 or (pre_inv >= 0.15 and turns <= 1)):
            el = _find_cop_element(cop_elements, "rickab back salto")
            if el:
                # Rickab is distinguished from Bajrang ½ Turn by absence of turn OR strong single-leg asymmetry
                turn_bonus = 0.10 if turns == 0 else (-0.08 if pre_inv >= 0.25 else 0.03)
                asym_bonus = 0.14 if pre_asym >= 22.0 else 0.0
                score = 0.56 + asym_bonus + turn_bonus + 0.08 * min(1.0, pre_inv)
                candidates.append({
                    "element": el,
                    "score": score,
                    "evidence": [
                        "Elevated/hooked pre-release position followed by an inverted back-salto flight phase to mat landing."
                    ],
                })

        if turns == 0 and straddle < 0.15 and pre_inv < 0.20:
            el = _find_cop_element(cop_elements, "lower cross back salto")
            if el:
                score = 0.60 + 0.12 * min(1.0, tuck) + (0.06 if not pre_elev else 0.0)
                candidates.append({
                    "element": el,
                    "score": score,
                    "evidence": [
                        f"Compact non-straddle inverted salto rotation without turning twist prior to landing."
                    ],
                })
    else:
        # Family 2: Non-Salto Upright / Arched / Turning Rope Dismounts
        if turns >= 2 and straight >= 0.55:
            el = _find_cop_element(cop_elements, "mayurphankhi full turn")
            if el:
                score = 0.72 + 0.12 * straight + 0.08 * arm_ext
                candidates.append({
                    "element": el,
                    "score": score,
                    "evidence": [
                        f"Extended non-salto release with sustained turning motion ({turns} facing reversals) during descent."
                    ],
                })
        elif turns == 1 and straight >= 0.55:
            el = _find_cop_element(cop_elements, "mayurphankhi ½ turn")
            if el:
                score = 0.72 + 0.12 * straight + 0.08 * arm_ext
                candidates.append({
                    "element": el,
                    "score": score,
                    "evidence": [
                        "Extended non-salto aerial descent with a half-turn facing reversal prior to mat landing."
                    ],
                })

        if turns == 0 and tuck >= 0.45 and straight < 0.45:
            el = _find_cop_element(cop_elements, "frog jump")
            if el:
                score = 0.70 + 0.16 * tuck
                candidates.append({
                    "element": el,
                    "score": score,
                    "evidence": [
                        "Non-inverted descent from the rope with sustained bent-knee frog/tucked leg posture in flight."
                    ],
                })

        if turns == 0 and straight >= 0.68 and arm_ext >= 0.55 and tuck < 0.30:
            el = _find_cop_element(cop_elements, "mayurphankhi")
            if el and "turn" not in el["name"].lower():
                score = 0.66 + 0.12 * straight + 0.08 * arm_ext
                candidates.append({
                    "element": el,
                    "score": score,
                    "evidence": [
                        "Extended straight-leg and outstretched-arm descent without salto inversion or turn."
                    ],
                })

        if turns == 0 and tuck < 0.40:
            el = _find_cop_element(cop_elements, "sadhi udi to dismount")
            if el:
                # Sadhi Udi overlaps with plain non-arched jump-off when arm/leg extension is moderate
                score = 0.56 + (0.10 if straight < 0.68 else 0.0)
                candidates.append({
                    "element": el,
                    "score": score,
                    "evidence": [
                        "Direct upright release and downward jump-off toward the mat without salto or turning."
                    ],
                })

    if not candidates:
        return None

    candidates.sort(key=lambda c: c["score"], reverse=True)
    top = candidates[0]
    runner_up = candidates[1] if len(candidates) > 1 else None
    margin = top["score"] - (runner_up["score"] if runner_up else 0.0)

    # Abstain honestly if top score is weak or two elements are virtually tied in 2D kinematics
    if top["score"] < 0.62:
        return None
    if runner_up is not None and margin < 0.06:
        return None

    confidence = (
        "moderate_evidence"
        if (top["score"] >= 0.74 and margin >= 0.10 and signals.get("mean_visibility", 0.0) >= 0.72)
        else "low_tentative"
    )

    return {
        "element": top["element"],
        "confidence": confidence,
        "score": round(top["score"], 3),
        "margin": round(margin, 3),
        "runner_up": runner_up["element"]["name"] if runner_up else None,
        "evidence": top["evidence"],
    }
