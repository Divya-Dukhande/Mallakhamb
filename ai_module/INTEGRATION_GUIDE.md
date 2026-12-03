# Node.js / MERN Integration Guide (`ai_module`)

This guide explains how the Node.js + Express backend (`backend/`) invokes the Python AI/ML analysis module (`ai_module/src/pipeline.py`) and consumes the standardized JSON report for the React judge review interface (`frontend/`).

---

## 1. Integration Architecture

```text
React Frontend  ──(multipart upload)──▶  Node.js / Express Backend
                                                  │
                              child_process.spawn("D:\\mca\\SEM3_PROJECT\\.venv\\Scripts\\python.exe", [...])
                                                  │
                                                  ▼
                                   ai_module/src/pipeline.py
                                      ├── validates video
                                      ├── extracts MediaPipe pose (mp.tasks)
                                      ├── computes posture, movement, holds
                                      ├── generates judge_report.json (Sections A–J)
                                      ├── saves evidence/*.jpg frames
                                      └── saves technical CSVs/logs under research/
                                                  │
                                                  ▼
React Frontend  ◀──(JSON + evidence image URLs)── Node.js Backend
```

**Important boundaries:**
- `ai_module` runs strictly as a Python CLI/module; there is no competing Python web UI in production.
- `ai_module` **never** writes to MongoDB/SQL directly—Node.js parses `judge_report.json` and persists records in the MERN database.
- The AI provides **decision-support observations only** (`human_verification_requirements.human_judge_has_final_authority === true`, `ai_assigns_scores_or_deductions === false`).

---

## 2. Python Interpreter & Dependencies

Always invoke the verified virtual environment interpreter that has MediaPipe (`1.2.0`, Tasks API) and OpenCV (`5.0.0`):

```text
D:\mca\SEM3_PROJECT\.venv\Scripts\python.exe
```

*(Recommended in Node.js: read `process.env.AI_PYTHON_PATH || "D:\\mca\\SEM3_PROJECT\\.venv\\Scripts\\python.exe"` from `.env` so paths stay configurable.)*

---

## 3. Exact CLI Interface (`ai_module/src/pipeline.py`)

### Command Syntax

```powershell
"D:\mca\SEM3_PROJECT\.venv\Scripts\python.exe" ai_module/src/pipeline.py `
  --video "<absolute_path_to_uploaded_video>" `
  --apparatus rope `
  --category auto `
  --video-id "<unique_submission_id>" `
  --output-dir "<absolute_dir_for_this_review>" `
  --json-out "<absolute_path_to_judge_report.json>"
```

### Supported CLI Arguments (Verified in `src/pipeline.py`)

| Flag | Required | Values / Default | Description |
| :--- | :---: | :--- | :--- |
| `--video` | **Yes** | File path | Path to input `.mp4`, `.mov`, `.avi`, `.mkv`, `.webm`, or `.m4v` video. |
| `--apparatus` | No | `rope` \| `pole` (default: `rope`) | Apparatus type (`rope` is the active validated implementation). |
| `--category` | No | `auto` \| `mount` \| `dismount` (default: `auto`) | Movement category. Use `auto` if the uploader did not specify Mount vs. Dismount. |
| `--declared-element` | No | String (default: `""`) | Optional official Code of Points element name declared by coach/athlete. |
| `--video-id` | No | String (default: auto `REV_...`) | Unique ID from Node.js/DB for this submission. |
| `--output-dir` | No | Directory path (default: `ai_module/outputs/reviews/<video_id>`) | Folder where `judge_report.json`, `evidence/*.jpg`, and `research/` files are written. |
| `--json-out` | No | File path (default: `<output-dir>/judge_report.json`) | Explicit output path for the standardized JSON report. |
| `--annotate-video` | No | Flag (default: off) | Also renders `research/pose_detected.mp4` with skeleton overlay (adds encoding time). |
| `--generate-graphs` | No | Flag (default: off) | Also generates diagnostic matplotlib plots. |
| `--print-json` | No | Flag (default: off) | Prints the entire `judge_report.json` to `stdout` instead of the compact summary object. |

### Exit Codes & `stdout` Behavior

- **Exit code `0`**: `processing_status` is `"completed"` or `"completed_with_limitations"`. The `--json-out` file is written and schema-valid.
- **Exit code `1`**: `processing_status` is `"failed"` (e.g., unreadable, corrupt, 0-byte, or `< 0.5s` video). **Even on failure**, `pipeline.py` writes a schema-valid JSON report at `--json-out` with `processing_status: "failed"`, `overall_assessment_status: "processing_failed"`, and `error_message` populated.
- **Without `--print-json`**, `stdout` prints a single-line JSON status summary:
  ```json
  {"ok": true, "processing_status": "completed", "video_id": "...", "identified_element": "Jump & Catch", "overall_assessment_status": "closer_judge_review_recommended", "error_message": null}
  ```
- **With `--print-json`**, `stdout` prints the full report JSON directly (keep `stderr` separate, because TensorFlow/MediaPipe logs `INFO`/`WARNING` lines to `stderr`).

---

## 4. Standardized JSON Output Contract

Full JSON Schema (Draft 2020-12): [schemas/judge_report.schema.json](file:///d:/mca/SEM3_RESEARCH_PROJECT/ai_module/schemas/judge_report.schema.json)

### Top-Level Fields (Consistent Across Every Video)

| Field | Type | Purpose for React UI / MongoDB |
| :--- | :--- | :--- |
| `schema_version` | `string` (`"1.0.0"`) | Contract version. |
| `processing_status` | `"completed" \| "completed_with_limitations" \| "failed"` | Pipeline execution status. |
| `error_message` | `string \| null` | Populated when `processing_status === "failed"`. |
| `video_metadata` | `object` | `video_id`, `filename`, `width`, `height`, `orientation`, `fps`, `total_frames`, `duration_seconds`, `duration_label`, `file_size_bytes`, `validation_status`, `validation_warnings`. |
| `apparatus` | `"Rope" \| "Pole"` | Apparatus name. |
| `category` | `"Mount" \| "Dismount" \| "Unknown"` | Resolved movement category. |
| `category_detection` | `object` | `{ detected_automatically, confidence, rationale }`. |
| `identified_element` | `string` | Official CoP element name or `"Unable to identify confidently"`. |
| `identification_confidence` | `string` | `"declared_supported" \| "declared_unconfirmed" \| "moderate_evidence" \| "low_tentative" \| "unable_to_identify"`. |
| `overall_assessment_status` | `string` | `"ready_for_routine_review" \| "closer_judge_review_recommended" \| "limited_video_evidence" \| "processing_failed"`. |
| `judge_report` | `object` | Structured Sections **`A_performance_overview`** through **`J_overall_performance_summary`** (plain language only). |
| `positive_observations` | `string[]` | Convenience array mirroring Section C ("What Went Well"). |
| `posture_observations` | `string[]` | Convenience array mirroring Section D observations. |
| `movement_and_balance_observations` | `string[]` | Convenience array mirroring Section E observations. |
| `hold_observations` | `object` | Mirrors Section F (`status`, `summary`, `candidate_holds[]`, `limitations[]`). |
| `possible_faults` | `object[]` | Mirrors Section G (`fault_id`, `title`, `description`, `timestamp_seconds`, `timestamp_label`, `time_window`, `cop_reference`, `visual_evidence_explanation`, `evidence_image_path`, `evidence_quality`, `confidence`, `human_verification_required`). |
| `timestamps` | `object[]` | Chronological clickable timeline moments (`key`, `timestamp_seconds`, `timestamp_label`, `title`, `description`, `category`, `evidence_image_path`). |
| `cop_references` | `object[]` | All Code of Points elements and execution rules cited in the report. |
| `evidence_paths` | `object` | `{ annotated_video_path, evidence_images[], research_dir }`. |
| `video_quality_limitations` | `string[]` | Quality notices and 2D assessment limitations. |
| `overall_summary` | `object` | Mirrors Section J (`summary_paragraph`, `what_went_well`, `areas_needing_attention`, `possible_faults_requiring_review`, `judge_verification_checklist`). |
| `human_verification_requirements` | `object` | `{ human_judge_has_final_authority: true, ai_assigns_scores_or_deductions: false, review_priority, items_to_verify, decision: { status, confirmed_element, comments } }`. |

---

## 5. Node.js / Express Integration Example

Add this helper service inside Divya's `backend/` (without modifying `ai_module/`):

```javascript
// Example: backend/services/aiAnalyzer.js
const { spawn } = require("child_process");
const fs = require("fs");
const path = require("path");

const PYTHON_BIN =
  process.env.AI_PYTHON_PATH ||
  "D:\\mca\\SEM3_PROJECT\\.venv\\Scripts\\python.exe";
const PIPELINE_SCRIPT = path.resolve(
  __dirname,
  "../../ai_module/src/pipeline.py"
);

function analyzeMallakhambVideo({
  videoPath,
  videoId,
  outputDir,
  apparatus = "rope",
  category = "auto",
  declaredElement = "",
}) {
  return new Promise((resolve, reject) => {
    const jsonOut = path.join(outputDir, "judge_report.json");
    const args = [
      PIPELINE_SCRIPT,
      "--video",
      videoPath,
      "--apparatus",
      apparatus,
      "--category",
      category,
      "--video-id",
      videoId,
      "--output-dir",
      outputDir,
      "--json-out",
      jsonOut,
    ];
    if (declaredElement) {
      args.push("--declared-element", declaredElement);
    }

    const proc = spawn(PYTHON_BIN, args, { windowsHide: true });
    let stdout = "";
    let stderr = "";

    proc.stdout.on("data", (chunk) => {
      stdout += chunk.toString();
    });
    proc.stderr.on("data", (chunk) => {
      stderr += chunk.toString();
    });

    // Safety timeout (e.g., 5 minutes for longer clips)
    const timer = setTimeout(() => {
      proc.kill("SIGKILL");
      reject(new Error("AI pipeline timed out."));
    }, 5 * 60 * 1000);

    proc.on("close", (code) => {
      clearTimeout(timer);
      if (fs.existsSync(jsonOut)) {
        try {
          const report = JSON.parse(fs.readFileSync(jsonOut, "utf-8"));
          return resolve({ exitCode: code, report, stderr });
        } catch (parseErr) {
          return reject(
            new Error(`Failed to parse judge_report.json: ${parseErr.message}`)
          );
        }
      }
      return reject(
        new Error(
          `Pipeline exited with code ${code} without JSON output. stderr: ${stderr}`
        )
      );
    });
  });
}

module.exports = { analyzeMallakhambVideo };
```

### Serving Evidence Images to React
1. `possible_faults[i].evidence_image_path` and `timestamps[i].evidence_image_path` contain absolute file paths inside `<outputDir>/evidence/*.jpg`.
2. In Express, map `<outputDir>/evidence` as a static route (e.g., `app.use("/api/evidence/:videoId", express.static(...))`) and transform each local filename (`path.basename(p)`) into a frontend URL such as `/api/evidence/${videoId}/${path.basename(p)}`.
3. Never expose `<outputDir>/research/` technical CSVs to the judge UI—keep them for backend logging or research inspection.
