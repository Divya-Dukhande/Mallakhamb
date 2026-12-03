# AI-Assisted Mallakhamb Performance Analysis & Judge Decision Support (`ai_module`)

An explainable, research-oriented Python AI/ML video analysis module built for **MCA Semester 3 Research Project** integration with a MERN web application.

> **Core Principle — Human Judges Hold Final Authority**  
> This module does **not** replace human Mallakhamb judges, assign official scores, or apply automatic Code of Points deductions. It extracts pose and movement signals from competition/practice videos and produces plain-language, timestamped, evidence-backed observations to assist judge review.

---

## 1. Project Purpose & Scope

- **Active Focus**: **Rope Mallakhamb — Mounts and Dismounts** (validated on 8 active Rope videos: 3 Mounts, 5 Dismounts).
- **Future Extension**: **Pole Mallakhamb** support is wired into [cop_reference.json](file:///d:/mca/SEM3_RESEARCH_PROJECT/ai_module/data/cop_reference.json) and the `--apparatus pole` pipeline parameter, without compromising the active Rope implementation.
- **Boundary**: This folder (`ai_module/`) strictly contains the Python AI/ML pipeline, dataset/reference data, automated tests, and JSON contracts for Divya's Node.js/Express/React MERN application.

---

## 2. AI/ML Pipeline Architecture

```mermaid
flowchart LR
    V["1. Video Input"] --> VAL["2. Video Validation<br/>(video_validator.py)"]
    VAL --> POSE["3. Pose Detection<br/>(pose_detection.py · MediaPipe Tasks)"]
    POSE --> QUAL["4. Landmark Quality<br/>(posture_analysis.py)"]
    POSE --> POST["5. Posture & Alignment<br/>(circular-safe smoothing)"]
    POST --> MOVE["6. Movement Features<br/>(movement_features.py)"]
    MOVE --> HOLD["7. Hold & Stability<br/>(hold_stability.py)"]
    HOLD --> JUDGE["8. Element ID & CoP Review<br/>(judge_logic.py + cop_reference.py)"]
    QUAL --> JUDGE
    JUDGE --> EVID["9. Evidence Frame Export<br/>(evidence_exporter.py)"]
    EVID --> OUT["10. Standard JSON (A–J) + Technical CSVs<br/>(report_schema.py · pipeline.py)"]
```

### Key Algorithmic Safeguards
1. **Performer Tracking Continuity** (`src/pose_detection.py`): Uses MediaPipe `PoseLandmarker` (`mp.tasks.vision.PoseLandmarker`, `RunningMode.VIDEO`, `num_poses=5`) with foreground-prominent initialization, hip-to-shoulder fallback centering when hips briefly occlude, and missed-frame jump tolerance.
2. **Wrap-Around-Free Angle Smoothing** (`src/posture_analysis.py`): Smooths `torso_lean` (`±180°`) and `shoulder_alignment`/`hip_alignment` (`±90°`) using circular sin/cos rolling medians so inverted rotations do not create artificial 180°–360° spikes, and exports monotonic `torso_vertical_angle`.
3. **Gap-Aware & FPS-Normalized Movement Features** (`src/movement_features.py`): Normalizes joint angular velocities by actual `dt` (handling ~30 fps and ~60 fps uniformly) and masks derivatives across prolonged missing-pose gaps (`> 0.25s`).
4. **Honest Hold Detection** (`src/hold_stability.py`): Caps low-movement thresholds to realistic angular-speed bounds (`15–28 deg/s`), requires `>= 0.35s` continuity, labels context (`start_of_clip`, `mid_performance`, `end_of_clip`), and never auto-declares an official hold from 2D speed alone.
5. **Conservative Element ID & Context-Aware Faults** (`src/judge_logic.py`): Never forces a classification—returns `"Unable to identify confidently"` when 2D evidence is ambiguous. Excludes pre-takeoff crouches, climbing steps, and landing absorption before flagging possible faults, and links every fault to an official **MFI Code of Points** rule (p. 22).

---

## 3. Folder Structure

```text
ai_module/
├── data/
│   ├── cop_reference.json          # MFI Code of Points (Nov 2022) tables & execution rules
│   ├── rope/
│   │   ├── video_inventory.csv     # 8 active Rope videos (M01, M03, M06, D01, D02, D04, D06, D07)
│   │   ├── mounts/                 # 3 active Mount videos
│   │   ├── dismounts/              # 5 active Dismount videos
│   │   └── unclear_videos/         # Preserved non-active clips
│   └── pole/                       # Preserved Pole reference clips (future extension)
├── models/
│   └── pose_landmarker_full.task   # MediaPipe Pose Landmarker Full model
├── outputs/
│   ├── rope/
│   │   ├── processed/              # Original research pose/posture/movement outputs (preserved)
│   │   │   └── pose_detection_rerun/ # Updated rerun pose outputs across all 8 Rope videos
│   │   ├── assessments/            # Original technical assessments (preserved)
│   │   ├── hold_stability/         # Original hold JSONs (preserved)
│   │   ├── research_evaluation/    # Original research summary (preserved)
│   │   └── rerun_evaluation/       # Updated judge_reports/, evidence/, assessments/, comparison_summary.md
│   └── reviews/                    # Single-video CLI review outputs
├── schemas/
│   └── judge_report.schema.json    # JSON Schema (Draft 2020-12) for MERN integration
├── src/
│   ├── pipeline.py                 # Unified end-to-end pipeline & Node.js CLI entry point
│   ├── video_validator.py          # Video readability, FPS, orientation & duration checks
│   ├── pose_detection.py           # MediaPipe Tasks pose extraction & performer tracking
│   ├── posture_analysis.py         # Joint angles, circular smoothing & landmark quality
│   ├── movement_features.py        # Velocity, symmetry & 1-sec variability features
│   ├── hold_stability.py           # Exploratory low-movement & stability detection
│   ├── cop_reference.py            # MFI Code of Points loader, normalizer & fault mapper
│   ├── judge_logic.py              # Explainable judge reasoning (Sections A–J)
│   ├── evidence_exporter.py        # Annotated JPEG evidence frame generator
│   ├── report_schema.py            # Contract validator & JSON schema exporter
│   ├── assessment.py               # Batch research evaluation CLI (`--research`)
│   ├── dynamic_pipeline.py         # Compatibility wrapper delegating to `pipeline.py`
│   ├── visualize_posture.py        # Diagnostic posture plotting (research only)
│   ├── review_server.py            # Legacy reference HTTP UI (kept untouched; not launched)
│   ├── judge_pages.py              # Legacy reference HTML templates (kept untouched)
│   └── *_backup.py                 # Preserved original backups (never overwritten)
├── tests/
│   ├── test_modules.py             # Unit tests for validation, CoP, posture, movement, holds
│   ├── test_schema_and_logic.py    # Tests for JSON contract & uncertainty handling
│   └── test_batch_rope_videos.py   # Integration tests across all 8 active Rope videos
├── INTEGRATION_GUIDE.md            # CLI & Node.js/Express integration docs for Divya
├── README.md                       # Project & viva documentation
└── requirements.txt                # Exact verified Python package versions
```

---

## 4. Technologies & Environment

- **Python**: `3.12.10` (existing environment: `D:\mca\SEM3_PROJECT\.venv\Scripts\python.exe`)
- **Pose Estimation**: `mediapipe==1.2.0` (using `mp.tasks` Vision `PoseLandmarker` API; `mp.solutions` is absent in MediaPipe 1.2.0)
- **Video & Image Processing**: `opencv-contrib-python==5.0.0` (`cv2 5.0.0`)
- **Numerical & Tabular Analysis**: `numpy==2.5.4`, `pandas==3.1.0`
- **Diagnostic Plotting**: `matplotlib==3.11.2`
- **Testing**: Python built-in `unittest`

To install in a fresh virtual environment:
```powershell
pip install -r ai_module/requirements.txt
```

---

## 5. Dataset Organization & Code of Points Integration

### Active Rope Inventory ([video_inventory.csv](file:///d:/mca/SEM3_RESEARCH_PROJECT/ai_module/data/rope/video_inventory.csv))
- **Mounts (3)**:
  - `M01`: `full_turn_catch.mp4` (`Full Turn Catch`, Category C, p. 49) — 1088×1920, 30.07 fps, 120 frames
  - `M03`: `jump_and_catch.mp4` (`Jump and Catch`, Category A, p. 49) — 1088×1920, 30.17 fps, 126 frames
  - `M06`: `jump_half_turn_straddle_l_shidi_climb_03.mp4` (`Jump to ½ Turn Straddle L; Shidi Climb 4 Steps`, Category B; B, p. 49) — 464×832, 59.94 fps, 467 frames
- **Dismounts (5)**:
  - `D01`: `VID_20261128_073129_037 - Trim.mp4` (`observed_movement`: Cross Bajrang Back; `cop_candidate`: Unverified) — 1088×1920, 30.21 fps, 122 frames
  - `D02`: `VID_20261128_074625_705 - Trim.mp4` (`observed_movement`: Bajrang Back; `cop_candidate`: Unverified) — 1088×1920, 30.00 fps, 254 frames
  - `D04`: `VID_20261128_075249_608 - Trim.mp4` (`observed_movement`: Bajrang Back; `cop_candidate`: Unverified) — 1088×1920, 30.08 fps, 215 frames
  - `D06`: `VID_20261128_082100_805 - Trim.mp4` (`observed_movement`: Bajrang Back; `cop_candidate`: Unverified) — 480×864, 30.08 fps, 124 frames
  - `D07`: `WhatsApp Video 2026-11-30 at 3.48.30 PM - Trim.mp4` (`observed_movement`: Bajrang Back; `cop_candidate`: Unverified) — 464×832, 60.00 fps, 504 frames

### Code of Points Traceability ([cop_reference.json](file:///d:/mca/SEM3_RESEARCH_PROJECT/ai_module/data/cop_reference.json))
- Transcribed from **MFI Code of Points (November 2022)**:
  - Rope Mounts (9 elements, p. 49) & Rope Dismounts (10 elements, p. 50)
  - Pole Mounts (18 elements, p. 24) & Pole Dismounts (21 elements, p. 25)
  - Execution Criteria (10 items, p. 22) & Minor Execution Deductions (16 rules, p. 22)
- Every flagged possible fault cites the exact criterion and related minor-deduction rule as a **reference note only**, never as an automated deduction.

---

## 6. How to Run

### Analyze a Single Video (CLI / Node.js Integration)
```powershell
& "D:\mca\SEM3_PROJECT\.venv\Scripts\python.exe" ai_module/src/pipeline.py `
  --video "ai_module/data/rope/mounts/jump_and_catch.mp4" `
  --apparatus rope `
  --category auto `
  --video-id "SAMPLE_01" `
  --output-dir "ai_module/outputs/reviews/SAMPLE_01"
```

### Run Batch Research Evaluation (8 Active Rope Videos)
```powershell
& "D:\mca\SEM3_PROJECT\.venv\Scripts\python.exe" ai_module/src/assessment.py --research
```

### Run Automated Tests
```powershell
& "D:\mca\SEM3_PROJECT\.venv\Scripts\python.exe" -m unittest discover -s ai_module/tests -p "test_*.py" -v
```

---

## 7. Output Files & Judge Report Structure

For each processed video, `pipeline.py` separates **judge-facing outputs** from **technical research files**:

- **Judge & Integration Output (`judge_report.json`)**:
  - **A. Performance Overview**: Video name, apparatus, category, identified element, confidence, status, duration.
  - **B. Element Identification**: Official element match or `"Unable to identify confidently"` with visual evidence and uncertainty notes.
  - **C. What Went Well**: Supported positive observations.
  - **D. Body Position and Alignment**: Plain-language posture observations (no raw angles/coordinates).
  - **E. Movement Control and Balance**: Trajectory, rotation, continuity, and tracking interruptions.
  - **F. Hold Analysis**: Mid-skill candidate hold intervals, timestamps, approximate durations, confidence, and limitations.
  - **G. Possible Execution Faults**: Plain-language description, timestamp, Code of Points criterion, visual evidence explanation, saved `.jpg` evidence path, quality/confidence, and `human_verification_required: true`.
  - **H. Completion and Landing**: Dismount completion and mat-landing steadiness (without inventing off-camera events).
  - **I. Video Quality and Assessment Limitations**: Occlusions, frame-edge clipping, missing start/end phases, and 2D limits.
  - **J. Overall Performance Summary**: Balanced narrative and human judge checklist (no arbitrary score or grade).
- **Evidence Images (`evidence/*.jpg`)**: Annotated video frames at key phases and fault timestamps.
- **Technical Research Outputs (`research/`)**: `pose_landmarks.csv`, `posture_analysis.csv`, `movement_features.csv`, `landmark_quality.json`, `hold_stability.json`, `technical_metrics.json`, `processing.log`, and optional `pose_detected.mp4`.

For full Node.js integration details, see [INTEGRATION_GUIDE.md](file:///d:/mca/SEM3_RESEARCH_PROJECT/ai_module/INTEGRATION_GUIDE.md).

---

## 8. Research Status, Limitations & Future Work

### Implemented vs. Tested vs. Experimental
- **Implemented & Tested**: Video validation (`portrait`/`landscape`/corrupt checks), MediaPipe `mp.tasks` pose extraction across all 8 Rope videos (8/8 succeeded), circular-safe posture smoothing, gap-aware movement features, hold stability analysis, Code of Points fault mapping, annotated evidence frame export, standardized JSON schema (`13/13` unit + integration tests passing).
- **Preliminary / Heuristic Functionality**: Rule-based element suggestion for Rope Mounts (`_infer_cautious_rope_candidate`) relies on 2D kinematic thresholds tuned on the small 3-mount sample and is strictly flagged as decision-support (`moderate_evidence` / `low_tentative`).
- **Not Claimed / Not Measured**: Formal classification accuracy, precision, recall, or F1 scores are **not** reported because the active dataset has only 8 videos (5 with `Unverified` CoP labels) and lacks frame-level ground-truth fault annotations from certified judges.

### Known Limitations
1. Single-camera 2D pose estimation cannot observe depth, hand-grip tightness, toe pointing, palm stretch, or subtle apparatus contact.
2. Fast rotational turns or athlete occlusion behind the rope cause temporary missing landmarks.
3. Rope dismounts (`D01`–`D07`) share overlapping inverted 2D kinematics and cannot be reliably separated into official CoP variations without multi-angle video or a larger labeled training set.
4. Pole Mallakhamb is structurally supported in `cop_reference.json` and CLI arguments, but has not yet been calibrated or validated on Pole videos.

### Future Improvements
- Collect and judge-annotate a larger multi-angle dataset (covering all 9 Rope mounts, 10 Rope dismounts, and Pole elements).
- Train and cross-validate a supervised temporal classifier (e.g., sequence model over normalized pose trajectories) once labeled data is sufficient.
- Incorporate apparatus/rope segmentation to measure hand-to-rope and body-to-rope contact directly.

---

## 9. MCA Viva Quick Reference

1. **Why not output an automatic score out of 10?**  
   Per the MFI Code of Points and competition rules, official deductions require judging subtle factors (grip, toe point, intentional choreography, apparatus contact) that 2D pose cannot verify. Our system is strictly **decision support**, never judge replacement.
2. **How do you handle different FPS and resolutions?**  
   MediaPipe outputs normalized `[0, 1]` coordinates converted using actual frame dimensions (`width × height`), and movement derivatives divide by actual frame time `dt = Δframe / fps` (tested on both ~30 fps and ~60 fps videos across 1088×1920, 480×864, and 464×832).
3. **Why circular smoothing for torso lean and alignment?**  
   Standard `atan2` angles wrap at `±180°` (and alignment at `±90°`). During inverted dismounts, linear median smoothing across `-179°` and `+179°` creates false 358° jumps; sin/cos circular smoothing prevents these artifacts.
4. **Why did `D01`–`D07` return `"Unable to identify confidently"`?**  
   Their `cop_candidate` labels are `Unverified` (`Bajrang Back` / `Cross Bajrang Back` do not match exact MFI CoP dismount names), and 2D pose cannot reliably distinguish subtle dismount variations—so the system reports uncertainty honestly instead of guessing.
5. **How does Divya's Node.js backend integrate with Python?**  
   Node.js spawns `D:\mca\SEM3_PROJECT\.venv\Scripts\python.exe ai_module/src/pipeline.py` with `--video`, `--output-dir`, and `--json-out`, reads the schema-validated `judge_report.json` (`schemas/judge_report.schema.json`), and serves `evidence/*.jpg` frames to the React frontend.
