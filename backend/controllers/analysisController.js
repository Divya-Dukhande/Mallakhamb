const fs = require("fs");
const path = require("path");
const db = require("../config/database");
const { ANALYSIS_OUTPUTS_ROOT, runPythonPipeline } = require("../services/aiService");

const ALLOWED_REVIEW_STATUSES = new Set([
  "Pending",
  "Confirmed",
  "Corrected",
  "Panel Review",
]);

function safeParseJson(raw) {
  if (!raw) return null;
  if (typeof raw === "object") return raw;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

function sanitizeReportForJudgeUi(report) {
  if (!report || typeof report !== "object") return null;
  const copy = JSON.parse(JSON.stringify(report));
  if (copy.evidence_paths && typeof copy.evidence_paths === "object") {
    delete copy.evidence_paths.research_dir;
    delete copy.evidence_paths.annotated_video_path;
  }
  return copy;
}

// Create a new analysis record and launch Python AI pipeline asynchronously
const startAnalysis = (req, res) => {
  const { video_id } = req.body;

  if (!video_id || !Number.isInteger(Number(video_id)) || Number(video_id) <= 0) {
    return res.status(400).json({
      success: false,
      message: "A valid video_id is required.",
    });
  }

  const checkVideoSql = `
    SELECT id, file_path, movement_type, apparatus, declared_element
    FROM videos
    WHERE id = ?
  `;

  db.query(checkVideoSql, [Number(video_id)], (err, videos) => {
    if (err) {
      console.error("Video lookup error:", err);
      return res.status(500).json({
        success: false,
        message: "Unable to check uploaded video.",
      });
    }

    if (videos.length === 0) {
      return res.status(404).json({
        success: false,
        message: "Video not found. Please upload a video first.",
      });
    }

    const videoRow = videos[0];
    const absVideoPath = path.resolve(__dirname, "..", videoRow.file_path);

    if (!fs.existsSync(absVideoPath)) {
      return res.status(404).json({
        success: false,
        message: "Uploaded video file is missing from server storage.",
      });
    }

    const insertSql = `
      INSERT INTO analyses (video_id, analysis_status)
      VALUES (?, 'pending')
    `;

    db.query(insertSql, [videoRow.id], (insertErr, result) => {
      if (insertErr) {
        console.error("Analysis creation error:", insertErr);
        return res.status(500).json({
          success: false,
          message: "Unable to create analysis record.",
        });
      }

      const analysisId = result.insertId;

      // Trigger asynchronous Python AI processing in the background
      setImmediate(() => {
        runPythonPipeline({
          analysisId,
          videoPath: absVideoPath,
          apparatus: videoRow.apparatus || "rope",
          movementType: videoRow.movement_type || "auto",
          declaredElement: videoRow.declared_element || "",
        }).catch((bgErr) => {
          console.error(`Background AI job error (${analysisId}):`, bgErr);
        });
      });

      return res.status(201).json({
        success: true,
        message: "Video accepted. AI analysis started asynchronously.",
        analysis: {
          id: analysisId,
          video_id: Number(videoRow.id),
          analysis_status: "processing",
        },
      });
    });
  });
};

// List analyses for History and Judge Reviews views
const listAnalyses = (req, res) => {
  const sql = `
    SELECT
      a.id AS analysis_id,
      a.video_id,
      a.analysis_status,
      a.result_json,
      a.error_message,
      a.created_at,
      a.completed_at,
      v.original_filename,
      v.stored_filename,
      v.movement_type,
      v.apparatus,
      r.status AS review_status,
      r.confirmed_element,
      r.judge_comments,
      r.updated_at AS reviewed_at
    FROM analyses a
    INNER JOIN videos v ON a.video_id = v.id
    LEFT JOIN reviews r ON r.analysis_id = a.id
    ORDER BY a.created_at DESC, a.id DESC
  `;

  db.query(sql, (err, rows) => {
    if (err) {
      console.error("Analysis list error:", err);
      return res.status(500).json({
        success: false,
        message: "Unable to load analyses.",
      });
    }

    const items = rows.map((row) => {
      const parsed = safeParseJson(row.result_json);
      return {
        analysis_id: row.analysis_id,
        video_id: row.video_id,
        original_filename: row.original_filename,
        movement_type: row.movement_type,
        apparatus: row.apparatus || "rope",
        analysis_status: row.analysis_status,
        error_message: row.error_message,
        created_at: row.created_at,
        completed_at: row.completed_at,
        video_url: row.stored_filename ? `/uploads/${row.stored_filename}` : null,
        identified_element: parsed?.identified_element || null,
        identification_confidence: parsed?.identification_confidence || null,
        overall_assessment_status: parsed?.overall_assessment_status || null,
        duration_label: parsed?.video_metadata?.duration_label || null,
        possible_faults_count: Array.isArray(parsed?.possible_faults)
          ? parsed.possible_faults.length
          : 0,
        review_status: row.review_status || "Pending",
        confirmed_element: row.confirmed_element || null,
        judge_comments: row.judge_comments || null,
        reviewed_at: row.reviewed_at || null,
      };
    });

    return res.status(200).json({
      success: true,
      analyses: items,
    });
  });
};

// Get full analysis details and judge-facing AI report by ID
const getAnalysisById = (req, res) => {
  const analysisId = Number(req.params.id);

  if (!Number.isInteger(analysisId) || analysisId <= 0) {
    return res.status(400).json({
      success: false,
      message: "Invalid analysis ID.",
    });
  }

  const sql = `
    SELECT
      a.id AS analysis_id,
      a.video_id,
      a.analysis_status,
      a.result_json,
      a.error_message,
      a.created_at,
      a.completed_at,
      v.original_filename,
      v.stored_filename,
      v.movement_type,
      v.apparatus,
      v.declared_element,
      r.status AS review_status,
      r.confirmed_element,
      r.judge_comments,
      r.updated_at AS reviewed_at
    FROM analyses a
    INNER JOIN videos v ON a.video_id = v.id
    LEFT JOIN reviews r ON r.analysis_id = a.id
    WHERE a.id = ?
  `;

  db.query(sql, [analysisId], (err, results) => {
    if (err) {
      console.error("Analysis retrieval error:", err);
      return res.status(500).json({
        success: false,
        message: "Unable to retrieve analysis details.",
      });
    }

    if (results.length === 0) {
      return res.status(404).json({
        success: false,
        message: "Analysis record not found.",
      });
    }

    const row = results[0];
    const parsed = safeParseJson(row.result_json);
    const judgeSafeReport = sanitizeReportForJudgeUi(parsed);
    const poseOverlayFile = path.join(
      ANALYSIS_OUTPUTS_ROOT,
      `analysis_${row.analysis_id}`,
      "research",
      "pose_detected.mp4"
    );
    const hasPoseOverlay = fs.existsSync(poseOverlayFile);

    return res.status(200).json({
      success: true,
      analysis: {
        analysis_id: row.analysis_id,
        video_id: row.video_id,
        analysis_status: row.analysis_status,
        error_message: row.error_message,
        created_at: row.created_at,
        completed_at: row.completed_at,
        original_filename: row.original_filename,
        movement_type: row.movement_type,
        apparatus: row.apparatus || "rope",
        declared_element: row.declared_element || null,
        video_url: row.stored_filename ? `/uploads/${row.stored_filename}` : null,
        pose_video_url: hasPoseOverlay
          ? `/api/pose-video/uploaded/${row.analysis_id}`
          : null,
        report: judgeSafeReport,
        result_json: judgeSafeReport,
        review: {
          status: row.review_status || "Pending",
          confirmed_element: row.confirmed_element || "",
          judge_comments: row.judge_comments || "",
          reviewed_at: row.reviewed_at || null,
        },
      },
    });
  });
};

// Persist human judge verification decision (human judge has final authority)
const submitJudgeReview = (req, res) => {
  const analysisId = Number(req.params.id);
  if (!Number.isInteger(analysisId) || analysisId <= 0) {
    return res.status(400).json({
      success: false,
      message: "Invalid analysis ID.",
    });
  }

  const status = String(req.body.status || "Pending").trim();
  const confirmedElement = req.body.confirmed_element
    ? String(req.body.confirmed_element).trim()
    : null;
  const judgeComments = req.body.judge_comments
    ? String(req.body.judge_comments).trim()
    : null;

  if (!ALLOWED_REVIEW_STATUSES.has(status)) {
    return res.status(400).json({
      success: false,
      message: "Invalid judge review status.",
    });
  }

  db.query(
    "SELECT id, analysis_status FROM analyses WHERE id = ?",
    [analysisId],
    (lookupErr, rows) => {
      if (lookupErr) {
        console.error("Review lookup error:", lookupErr);
        return res.status(500).json({
          success: false,
          message: "Unable to verify analysis record.",
        });
      }

      if (rows.length === 0) {
        return res.status(404).json({
          success: false,
          message: "Analysis record not found.",
        });
      }

      if (rows[0].analysis_status !== "completed") {
        return res.status(400).json({
          success: false,
          message: "Judge review can only be submitted after AI analysis completes.",
        });
      }

      const upsertSql = `
        INSERT INTO reviews (analysis_id, status, confirmed_element, judge_comments)
        VALUES (?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
          status = VALUES(status),
          confirmed_element = VALUES(confirmed_element),
          judge_comments = VALUES(judge_comments),
          updated_at = CURRENT_TIMESTAMP
      `;

      db.query(
        upsertSql,
        [analysisId, status, confirmedElement, judgeComments],
        (saveErr) => {
          if (saveErr) {
            console.error("Judge review save error:", saveErr);
            return res.status(500).json({
              success: false,
              message: "Unable to save judge review.",
            });
          }

          return res.status(200).json({
            success: true,
            message: "Judge review saved successfully.",
            review: {
              analysis_id: analysisId,
              status,
              confirmed_element: confirmedElement,
              judge_comments: judgeComments,
            },
          });
        }
      );
    }
  );
};

module.exports = {
  startAnalysis,
  listAnalyses,
  getAnalysisById,
  submitJudgeReview,
};
