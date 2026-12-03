
const { spawn } = require("child_process");
const fs = require("fs");
const path = require("path");
const db = require("../config/database");

// Python interpreter: use the current project's virtual environment.
const PYTHON_BIN = process.env.AI_PYTHON_PATH
  ? path.resolve(process.env.AI_PYTHON_PATH)
  : path.resolve(
    __dirname,
    "../../ai_module/venv/Scripts/python.exe"
  );

// AI pipeline locations
const PIPELINE_SCRIPT = path.resolve(
  __dirname,
  "../../ai_module/src/pipeline.py"
);

const ANALYSIS_OUTPUTS_ROOT = path.resolve(
  __dirname,
  "..",
  "analysis_outputs"
);

const AI_TIMEOUT_MS = Number(
  process.env.AI_TIMEOUT_MS || 10 * 60 * 1000
);

const REQUIRED_SECTIONS = [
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
];

const activeJobs = new Map();

// --------------------------------------------------
// VALIDATE AI REPORT
// --------------------------------------------------

function validateJudgeReportPayload(report) {
  if (!report || typeof report !== "object") {
    return "AI report is not a valid JSON object.";
  }

  if (!report.schema_version || !report.processing_status) {
    return "AI report is missing schema_version or processing_status.";
  }

  if (!report.judge_report || typeof report.judge_report !== "object") {
    return "AI report is missing judge_report sections.";
  }

  for (const sec of REQUIRED_SECTIONS) {
    if (!(sec in report.judge_report)) {
      return `AI report is missing section ${sec}.`;
    }
  }

  const hvr = report.human_verification_requirements;

  if (
    !hvr ||
    hvr.human_judge_has_final_authority !== true ||
    hvr.ai_assigns_scores_or_deductions !== false
  ) {
    return "AI report failed judge-authority policy validation.";
  }

  return null;
}

// --------------------------------------------------
// ATTACH EVIDENCE URLS
// --------------------------------------------------

function attachEvidenceUrls(report, analysisFolderName) {
  const toEvidenceUrl = (rawPath) => {
    if (!rawPath) return null;

    const filename = path.basename(String(rawPath));

    return `/api/evidence/${encodeURIComponent(
      analysisFolderName
    )}/${encodeURIComponent(filename)}`;
  };

  const cloned = JSON.parse(JSON.stringify(report));

  if (Array.isArray(cloned.possible_faults)) {
    cloned.possible_faults = cloned.possible_faults.map((f) => ({
      ...f,
      evidence_image_url: toEvidenceUrl(f.evidence_image_path),
    }));
  }

  if (
    cloned.judge_report &&
    Array.isArray(cloned.judge_report.G_possible_execution_faults)
  ) {
    cloned.judge_report.G_possible_execution_faults =
      cloned.judge_report.G_possible_execution_faults.map((f) => ({
        ...f,
        evidence_image_url: toEvidenceUrl(f.evidence_image_path),
      }));
  }

  if (Array.isArray(cloned.timestamps)) {
    cloned.timestamps = cloned.timestamps.map((t) => ({
      ...t,
      evidence_image_url: toEvidenceUrl(t.evidence_image_path),
    }));
  }

  if (
    cloned.evidence_paths &&
    Array.isArray(cloned.evidence_paths.evidence_images)
  ) {
    cloned.evidence_paths.evidence_image_urls =
      cloned.evidence_paths.evidence_images.map(toEvidenceUrl);
  }

  return cloned;
}

// --------------------------------------------------
// UPDATE DATABASE ANALYSIS STATUS
// --------------------------------------------------

function updateAnalysisRow(
  analysisId,
  status,
  resultJson,
  errorMessage
) {
  return new Promise((resolve, reject) => {
    const isTerminal =
      status === "completed" || status === "failed";

    const sql = isTerminal
      ? `UPDATE analyses
         SET analysis_status = ?,
             result_json = ?,
             error_message = ?,
             completed_at = NOW()
         WHERE id = ?`
      : `UPDATE analyses
         SET analysis_status = ?,
             result_json = ?,
             error_message = ?
         WHERE id = ?`;

    db.query(
      sql,
      [
        status,
        resultJson ? JSON.stringify(resultJson) : null,
        errorMessage || null,
        analysisId,
      ],
      (err) => {
        if (err) {
          console.error(
            `[AI Pipeline] Failed to update analysis ${analysisId}:`,
            err.message
          );
          return reject(err);
        }

        console.log(
          `[AI Pipeline] Analysis ${analysisId} status updated to: ${status}`
        );

        resolve();
      }
    );
  });
}

// --------------------------------------------------
// RUN PYTHON AI PIPELINE
// --------------------------------------------------

function runPythonPipeline({
  analysisId,
  videoPath,
  apparatus = "rope",
  movementType = "auto",
  declaredElement = "",
}) {
  if (activeJobs.has(analysisId)) {
    console.log(
      `[AI Pipeline] Analysis ${analysisId} is already running.`
    );

    return activeJobs.get(analysisId);
  }

  const jobPromise = (async () => {
    const folderName = `analysis_${analysisId}`;

    const outputDir = path.join(
      ANALYSIS_OUTPUTS_ROOT,
      folderName
    );

    const jsonOut = path.join(
      outputDir,
      "judge_report.json"
    );

    fs.mkdirSync(outputDir, { recursive: true });

    console.log("======================================");
    console.log(`[AI Pipeline] Starting analysis ${analysisId}`);
    console.log("[AI Pipeline] Python:", PYTHON_BIN);
    console.log("[AI Pipeline] Script:", PIPELINE_SCRIPT);
    console.log("[AI Pipeline] Video:", videoPath);
    console.log("[AI Pipeline] Output:", outputDir);
    console.log("======================================");

    await updateAnalysisRow(
      analysisId,
      "processing",
      null,
      null
    );

    // Check Python interpreter
    if (!fs.existsSync(PYTHON_BIN)) {
      const message =
        `Python interpreter not found: ${PYTHON_BIN}`;

      console.error("[AI Pipeline]", message);

      await updateAnalysisRow(
        analysisId,
        "failed",
        null,
        message
      );

      return;
    }

    // Check Python pipeline script
    if (!fs.existsSync(PIPELINE_SCRIPT)) {
      const message =
        `AI pipeline script not found: ${PIPELINE_SCRIPT}`;

      console.error("[AI Pipeline]", message);

      await updateAnalysisRow(
        analysisId,
        "failed",
        null,
        message
      );

      return;
    }

    // Check uploaded video
    if (!fs.existsSync(videoPath)) {
      const message =
        "Uploaded video file could not be found on the server.";

      console.error("[AI Pipeline]", message);

      await updateAnalysisRow(
        analysisId,
        "failed",
        null,
        message
      );

      return;
    }

    // Remove an old report before starting this analysis.
    if (fs.existsSync(jsonOut)) {
      fs.unlinkSync(jsonOut);
    }

    const args = [
      PIPELINE_SCRIPT,
      "--video",
      videoPath,
      "--apparatus",
      (apparatus || "rope").toLowerCase(),
      "--category",
      (movementType || "auto").toLowerCase(),
      "--video-id",
      `ANALYSIS_${analysisId}`,
      "--output-dir",
      outputDir,
      "--json-out",
      jsonOut,
      "--annotate-video",
    ];

    if (declaredElement && String(declaredElement).trim()) {
      args.push(
        "--declared-element",
        String(declaredElement).trim()
      );
    }

    await new Promise((resolve) => {
      console.log("[AI Pipeline] Launching Python process...");

      const proc = spawn(PYTHON_BIN, args, {
        windowsHide: true,
        cwd: path.resolve(__dirname, "../.."),
        env: {
          ...process.env,
          PYTHONUNBUFFERED: "1",
        },
      });

      let stdout = "";
      let stderr = "";
      let timedOut = false;
      let settled = false;

      const finish = () => {
        if (settled) return;
        settled = true;
        resolve();
      };

      // Capture Python output
      proc.stdout.on("data", (chunk) => {
        const output = chunk.toString();
        stdout += output;

        console.log("[AI Python]", output.trimEnd());
      });

      // Capture Python errors
      proc.stderr.on("data", (chunk) => {
        const output = chunk.toString();
        stderr += output;

        console.error("[AI Python Error]", output.trimEnd());
      });

      // Timeout
      const timer = setTimeout(() => {
        timedOut = true;

        console.error(
          `[AI Pipeline] Analysis ${analysisId} exceeded timeout.`
        );

        proc.kill();
      }, AI_TIMEOUT_MS);

      // Process startup error
      proc.on("error", async (spawnErr) => {
        clearTimeout(timer);

        console.error(
          "[AI Pipeline] Failed to start Python:",
          spawnErr
        );

        try {
          await updateAnalysisRow(
            analysisId,
            "failed",
            null,
            `Failed to start Python AI pipeline: ${spawnErr.message}`
          );
        } catch (dbErr) {
          console.error("[AI Pipeline] Database update failed:", dbErr);
        }

        finish();
      });

      // Process finished
      proc.on("close", async (code, signal) => {
        clearTimeout(timer);

        console.log(
          `[AI Pipeline] Python process closed. Exit code: ${code}, Signal: ${signal}`
        );

        if (timedOut) {
          try {
            await updateAnalysisRow(
              analysisId,
              "failed",
              null,
              "AI analysis timed out before finishing."
            );
          } catch (err) {
            console.error("[AI Pipeline] Database update failed:", err);
          }

          return finish();
        }

        // Check final report
        if (!fs.existsSync(jsonOut)) {
          const message =
            `AI pipeline exited with code ${code} without generating judge_report.json. ` +
            `STDERR: ${stderr.slice(-3000)} ` +
            `STDOUT: ${stdout.slice(-1500)}`;

          console.error("[AI Pipeline]", message);

          try {
            await updateAnalysisRow(
              analysisId,
              "failed",
              null,
              message
            );
          } catch (err) {
            console.error("[AI Pipeline] Database update failed:", err);
          }

          return finish();
        }

        // Read and validate report
        try {
          const raw = fs.readFileSync(jsonOut, "utf-8");
          const parsed = JSON.parse(raw);

          const validationError =
            validateJudgeReportPayload(parsed);

          if (validationError) {
            await updateAnalysisRow(
              analysisId,
              "failed",
              null,
              validationError
            );

            return finish();
          }

          const enriched = attachEvidenceUrls(
            parsed,
            folderName
          );

          if (
            code !== 0 ||
            enriched.processing_status === "failed"
          ) {
            await updateAnalysisRow(
              analysisId,
              "failed",
              enriched,
              enriched.error_message ||
              `AI pipeline reported failure (exit code ${code}).`
            );

            return finish();
          }

          await updateAnalysisRow(
            analysisId,
            "completed",
            enriched,
            null
          );

          console.log(
            `[AI Pipeline] Analysis ${analysisId} completed successfully.`
          );

          finish();
        } catch (parseErr) {
          console.error(
            "[AI Pipeline] Report processing error:",
            parseErr
          );

          try {
            await updateAnalysisRow(
              analysisId,
              "failed",
              null,
              `Failed to parse AI output JSON: ${parseErr.message}`
            );
          } catch (err) {
            console.error("[AI Pipeline] Database update failed:", err);
          }

          finish();
        }
      });
    });
  })().catch(async (error) => {
    console.error(
      `[AI Pipeline] Unexpected error in analysis ${analysisId}:`,
      error
    );

    try {
      await updateAnalysisRow(
        analysisId,
        "failed",
        null,
        error.message || "Unexpected AI pipeline error."
      );
    } catch (dbErr) {
      console.error(
        "[AI Pipeline] Could not update failed status:",
        dbErr
      );
    }
  }).finally(() => {
    activeJobs.delete(analysisId);
  });

  activeJobs.set(analysisId, jobPromise);

  return jobPromise;
}

// --------------------------------------------------
// EXPORTS
// --------------------------------------------------

module.exports = {
  ANALYSIS_OUTPUTS_ROOT,
  runPythonPipeline,
  validateJudgeReportPayload,
};
