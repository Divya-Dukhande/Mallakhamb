const fs = require("fs");
const path = require("path");
const db = require("../config/database");
const { ANALYSIS_OUTPUTS_ROOT } = require("../services/aiService");

const AI_MODULE_ROOT = path.resolve(__dirname, "../../ai_module");
const ROPE_INVENTORY_CSV = path.join(AI_MODULE_ROOT, "data", "rope", "video_inventory.csv");
const COP_REF_JSON = path.join(AI_MODULE_ROOT, "data", "cop_reference.json");
const RERUN_REPORTS_DIR = path.join(
  AI_MODULE_ROOT,
  "outputs",
  "rope",
  "rerun_evaluation",
  "judge_reports"
);
const RERUN_RESEARCH_JSON = path.join(
  AI_MODULE_ROOT,
  "outputs",
  "rope",
  "rerun_evaluation",
  "research_evaluation",
  "research_summary.json"
);
const RERUN_PROCESSED_DIR = path.join(
  AI_MODULE_ROOT,
  "outputs",
  "rope",
  "processed",
  "pose_detection_rerun"
);
const ORIG_PROCESSED_DIR = path.join(AI_MODULE_ROOT, "outputs", "rope", "processed");
const GRAPHS_DIR = path.join(AI_MODULE_ROOT, "outputs", "rope", "graphs");
const POLE_DATA_DIR = path.join(AI_MODULE_ROOT, "data", "pole");

function safeReadJson(filePath) {
  try {
    if (!fs.existsSync(filePath)) return null;
    return JSON.parse(fs.readFileSync(filePath, "utf-8"));
  } catch {
    return null;
  }
}

function parseSimpleCsv(filePath) {
  if (!fs.existsSync(filePath)) return [];
  const raw = fs.readFileSync(filePath, "utf-8").replace(/^\uFEFF/, "");
  const lines = raw.split(/\r?\n/).filter((l) => l.trim().length > 0);
  if (lines.length < 2) return [];
  const headers = lines[0].split(",").map((h) => h.trim());
  return lines.slice(1).map((line) => {
    const vals = line.split(",");
    const obj = {};
    headers.forEach((h, idx) => {
      obj[h] = (vals[idx] ?? "").trim();
    });
    return obj;
  });
}

function increment(map, key) {
  const k = key || "Unknown";
  map[k] = (map[k] || 0) + 1;
}

function toChartArray(map) {
  return Object.entries(map)
    .map(([label, count]) => ({ label, count }))
    .sort((a, b) => b.count - a.count);
}

function summarizeReportList(records) {
  const mountVsDismount = { Mount: 0, Dismount: 0, Unknown: 0 };
  const ropeVsPole = { Rope: 0, "Pole (Experimental)": 0 };
  const analysisStatus = { pending: 0, processing: 0, completed: 0, failed: 0 };
  const faultCounts = {};
  const postureStatusCounts = {};
  const movementStatusCounts = {};
  const holdStatusCounts = {};
  const confidenceCounts = {};
  const judgeVsPending = {
    "Judge Confirmed": 0,
    "Judge Corrected": 0,
    "Panel Review": 0,
    "Pending Judge Review": 0,
  };

  let kneeControlledCount = 0;
  let symmetryBalancedCount = 0;
  let invertedObservedCount = 0;
  let reportsWithPosture = 0;

  for (const rec of records) {
    const app = String(rec.apparatus || "rope").toLowerCase();
    if (app === "pole") ropeVsPole["Pole (Experimental)"] += 1;
    else ropeVsPole.Rope += 1;

    const cat = String(rec.category || rec.movement_type || "unknown").toLowerCase();
    if (cat === "mount") mountVsDismount.Mount += 1;
    else if (cat === "dismount") mountVsDismount.Dismount += 1;
    else mountVsDismount.Unknown += 1;

    const st = String(rec.analysis_status || "completed").toLowerCase();
    if (st in analysisStatus) analysisStatus[st] += 1;
    else increment(analysisStatus, st);

    const revStatus = rec.review_status || "Pending";
    if (revStatus === "Confirmed") judgeVsPending["Judge Confirmed"] += 1;
    else if (revStatus === "Corrected") judgeVsPending["Judge Corrected"] += 1;
    else if (revStatus === "Panel Review") judgeVsPending["Panel Review"] += 1;
    else judgeVsPending["Pending Judge Review"] += 1;

    const report = rec.report;
    if (!report || !report.judge_report) continue;

    const jr = report.judge_report;
    increment(confidenceCounts, report.identification_confidence || "unable_to_identify");

    const faults = Array.isArray(report.possible_faults) ? report.possible_faults : [];
    for (const f of faults) {
      increment(faultCounts, f.title || "Unspecified Observation");
    }

    if (jr.D_body_position_and_alignment) {
      reportsWithPosture += 1;
      increment(postureStatusCounts, jr.D_body_position_and_alignment.status);
      const obsText = (jr.D_body_position_and_alignment.observations || []).join(" ").toLowerCase();
      if (obsText.includes("mostly extended")) kneeControlledCount += 1;
      if (obsText.includes("generally balanced")) symmetryBalancedCount += 1;
      if (obsText.includes("upside-down") || obsText.includes("inverted")) invertedObservedCount += 1;
    }

    if (jr.E_movement_control_and_balance) {
      increment(movementStatusCounts, jr.E_movement_control_and_balance.status);
    }

    if (jr.F_hold_analysis) {
      increment(holdStatusCounts, jr.F_hold_analysis.status);
    }
  }

  return {
    totalRecords: records.length,
    mountVsDismount: toChartArray(mountVsDismount).filter((x) => x.count > 0 || x.label !== "Unknown"),
    ropeVsPole: toChartArray(ropeVsPole),
    analysisStatus: toChartArray(analysisStatus),
    frequentFaults: toChartArray(faultCounts),
    postureTrends: {
      statusDistribution: toChartArray(postureStatusCounts),
      observationsBreakdown: [
        { label: "Legs Mostly Extended", count: kneeControlledCount },
        { label: "Balanced Left/Right Symmetry", count: symmetryBalancedCount },
        { label: "Inverted Phase Observed", count: invertedObservedCount },
      ],
      reportsEvaluated: reportsWithPosture,
    },
    movementTrends: toChartArray(movementStatusCounts),
    holdStabilityTrends: toChartArray(holdStatusCounts),
    confidenceDistribution: toChartArray(confidenceCounts),
    judgeReviewDistribution: toChartArray(judgeVsPending),
  };
}

function loadDatasetRecords(filters) {
  const inventory = parseSimpleCsv(ROPE_INVENTORY_CSV);
  const invMap = new Map(inventory.map((r) => [r.video_id, r]));
  const records = [];

  if (fs.existsSync(RERUN_REPORTS_DIR)) {
    const files = fs.readdirSync(RERUN_REPORTS_DIR).filter((f) => f.endsWith("_judge_report.json"));
    for (const file of files.sort()) {
      const report = safeReadJson(path.join(RERUN_REPORTS_DIR, file));
      if (!report) continue;
      const vid = report.video_metadata?.video_id || file.replace("_judge_report.json", "");
      const invRow = invMap.get(vid) || {};
      const apparatus = String(report.apparatus || invRow.apparatus || "rope").toLowerCase();
      const category = String(report.category || invRow.action || "unknown").toLowerCase();

      if (filters.apparatus !== "all" && apparatus !== filters.apparatus) continue;
      if (filters.category !== "all" && category !== filters.category) continue;
      // Dataset clips are pre-recorded benchmark files without upload dates; if date filter is active, exclude unless no date filter
      if (filters.startDate || filters.endDate) continue;

      records.push({
        source: "dataset",
        video_id: vid,
        apparatus,
        category,
        analysis_status: "completed",
        review_status: "Pending",
        report,
      });
    }
  }
  return records;
}

function getDatasetClassDistribution(filters) {
  const inventory = parseSimpleCsv(ROPE_INVENTORY_CSV);
  const ropeClassMap = {};
  for (const row of inventory) {
    const app = String(row.apparatus || "rope").toLowerCase();
    const act = String(row.action || "").toLowerCase();
    if (filters.apparatus !== "all" && app !== filters.apparatus) continue;
    if (filters.category !== "all" && act !== filters.category) continue;

    const label =
      row.cop_candidate && row.cop_candidate.toLowerCase() !== "unverified"
        ? row.cop_candidate
        : `${row.observed_movement || "Unknown"} (Unverified)`;
    increment(ropeClassMap, label);
  }

  let poleMountsCount = 0;
  let poleDismountsCount = 0;
  if (fs.existsSync(path.join(POLE_DATA_DIR, "mounts"))) {
    poleMountsCount = fs
      .readdirSync(path.join(POLE_DATA_DIR, "mounts"))
      .filter((f) => /\.(mp4|mov|avi)$/i.test(f)).length;
  }
  if (fs.existsSync(path.join(POLE_DATA_DIR, "dismounts"))) {
    poleDismountsCount = fs
      .readdirSync(path.join(POLE_DATA_DIR, "dismounts"))
      .filter((f) => /\.(mp4|mov|avi)$/i.test(f)).length;
  }

  return {
    ropeActiveClasses: toChartArray(ropeClassMap),
    ropeActiveTotal: inventory.length,
    poleRawUnprocessed: {
      experimental: true,
      mounts: poleMountsCount,
      dismounts: poleDismountsCount,
      total: poleMountsCount + poleDismountsCount,
    },
  };
}

// GET /api/analytics/overview
const getAnalyticsOverview = (req, res) => {
  const apparatus = String(req.query.apparatus || "all").toLowerCase();
  const category = String(req.query.category || "all").toLowerCase();
  const startDate = req.query.startDate ? String(req.query.startDate).trim() : "";
  const endDate = req.query.endDate ? String(req.query.endDate).trim() : "";
  const source = String(req.query.source || "combined").toLowerCase();

  const filters = { apparatus, category, startDate, endDate, source };

  const sql = `
    SELECT
      a.id AS analysis_id,
      a.video_id,
      a.analysis_status,
      a.result_json,
      a.created_at,
      v.original_filename,
      v.movement_type,
      v.apparatus,
      r.status AS review_status
    FROM analyses a
    INNER JOIN videos v ON a.video_id = v.id
    LEFT JOIN reviews r ON r.analysis_id = a.id
    ORDER BY a.created_at DESC
  `;

  db.query(sql, (err, rows) => {
    if (err) {
      console.error("Analytics MySQL query error:", err);
      return res.status(500).json({
        success: false,
        message: "Unable to query MySQL analytics records.",
      });
    }

    const mysqlRecords = [];
    for (const row of rows) {
      const parsed = safeReadJsonFromText(row.result_json);
      const rowApp = String(row.apparatus || parsed?.apparatus || "rope").toLowerCase();
      const rowCat = String(
        parsed?.category || row.movement_type || "unknown"
      ).toLowerCase();

      if (apparatus !== "all" && rowApp !== apparatus) continue;
      if (category !== "all" && rowCat !== category) continue;

      if (startDate || endDate) {
        const dt = row.created_at ? new Date(row.created_at).toISOString().slice(0, 10) : "";
        if (startDate && (!dt || dt < startDate)) continue;
        if (endDate && (!dt || dt > endDate)) continue;
      }

      mysqlRecords.push({
        source: "mysql",
        analysis_id: row.analysis_id,
        video_id: row.video_id,
        apparatus: rowApp,
        category: rowCat,
        analysis_status: row.analysis_status,
        review_status: row.review_status || "Pending",
        report: parsed,
      });
    }

    const datasetRecords = loadDatasetRecords(filters);
    const activeRecords =
      source === "mysql"
        ? mysqlRecords
        : source === "dataset"
          ? datasetRecords
          : [...mysqlRecords, ...datasetRecords];

    // Keep Rope and Pole analytics strictly separated
    const ropeRecords = activeRecords.filter((r) => r.apparatus === "rope");
    const poleRecords = activeRecords.filter((r) => r.apparatus === "pole");

    return res.status(200).json({
      success: true,
      filters,
      counts: {
        mysqlUploadedAnalyses: mysqlRecords.length,
        datasetBaselineReports: datasetRecords.length,
        combinedFilteredRecords: activeRecords.length,
      },
      summary: summarizeReportList(activeRecords),
      byApparatus: {
        rope: {
          label: "Rope Mallakhamb (Tested)",
          experimental: false,
          summary: summarizeReportList(ropeRecords),
        },
        pole: {
          label: "Pole Mallakhamb (Experimental)",
          experimental: true,
          summary: summarizeReportList(poleRecords),
        },
      },
      datasetClassDistribution: getDatasetClassDistribution(filters),
    });
  });
};

function safeReadJsonFromText(raw) {
  if (!raw) return null;
  if (typeof raw === "object") return raw;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

// GET /api/analytics/pose-visualizations
const getPoseVisualizations = (req, res) => {
  const sql = `
    SELECT
      a.id AS analysis_id,
      a.video_id,
      a.analysis_status,
      a.result_json,
      a.created_at,
      v.original_filename,
      v.stored_filename,
      v.movement_type,
      v.apparatus
    FROM analyses a
    INNER JOIN videos v ON a.video_id = v.id
    WHERE a.analysis_status = 'completed'
    ORDER BY a.id DESC
  `;

  db.query(sql, (err, rows) => {
    if (err) {
      console.error("Pose visualizations MySQL error:", err);
      return res.status(500).json({
        success: false,
        message: "Unable to load uploaded pose visualizations.",
      });
    }

    const uploaded = rows.map((row) => {
      const parsed = safeReadJsonFromText(row.result_json);
      const researchDir = path.join(
        ANALYSIS_OUTPUTS_ROOT,
        `analysis_${row.analysis_id}`,
        "research"
      );
      const overlayFile = path.join(researchDir, "pose_detected.mp4");
      const landmarksFile = path.join(researchDir, "pose_landmarks.csv");
      const techMetrics = safeReadJson(path.join(researchDir, "technical_metrics.json"));
      const lq = techMetrics?.landmark_quality || {};
      return {
        key: `uploaded_${row.analysis_id}`,
        source: "mysql",
        analysis_id: row.analysis_id,
        title: row.original_filename,
        apparatus: row.apparatus || "rope",
        category: parsed?.category || row.movement_type,
        identified_element: parsed?.identified_element || "Unknown",
        duration_label: parsed?.video_metadata?.duration_label || "",
        fps: parsed?.video_metadata?.fps || null,
        detection_coverage_ratio: lq.detection_coverage_ratio ?? null,
        mean_landmark_visibility: lq.mean_visibility ?? null,
        quality_tier: lq.quality_tier || null,
        original_video_url: row.stored_filename ? `/uploads/${row.stored_filename}` : null,
        pose_video_url: fs.existsSync(overlayFile)
          ? `/api/pose-video/uploaded/${row.analysis_id}`
          : null,
        landmarks_url: fs.existsSync(landmarksFile)
          ? `/api/analytics/pose-landmarks/uploaded/${row.analysis_id}`
          : null,
        created_at: row.created_at,
      };
    });

    const inventory = parseSimpleCsv(ROPE_INVENTORY_CSV);
    const researchSummary = safeReadJson(RERUN_RESEARCH_JSON) || [];
    const metricByVid = new Map(researchSummary.map((m) => [m.video_id, m]));

    const dataset = [];
    for (const row of inventory) {
      const vid = row.video_id;
      const actionFolder = `${String(row.action || "").toLowerCase()}s`;
      const origPath = path.join(AI_MODULE_ROOT, "data", "rope", actionFolder, row.filename);
      const rerunDir = fs.existsSync(RERUN_PROCESSED_DIR)
        ? fs.readdirSync(RERUN_PROCESSED_DIR).find((d) => d.startsWith(`${vid}_`))
        : null;
      const origDir = fs.existsSync(ORIG_PROCESSED_DIR)
        ? fs.readdirSync(ORIG_PROCESSED_DIR).find((d) => d.startsWith(`${vid}_`))
        : null;
      const chosenFolder = rerunDir
        ? path.join(RERUN_PROCESSED_DIR, rerunDir)
        : origDir
          ? path.join(ORIG_PROCESSED_DIR, origDir)
          : null;
      const overlayExists =
        chosenFolder && fs.existsSync(path.join(chosenFolder, "pose_detected.mp4"));
      const landmarksExists =
        chosenFolder && fs.existsSync(path.join(chosenFolder, "pose_landmarks.csv"));
      const metrics = metricByVid.get(vid) || {};

      dataset.push({
        key: `dataset_${vid}`,
        source: "dataset",
        video_id: vid,
        title: `${vid} — ${row.filename}`,
        apparatus: "rope",
        category: row.action,
        identified_element: metrics.identified_element || row.observed_movement,
        duration_label: metrics.duration_seconds ? `${Number(metrics.duration_seconds).toFixed(2)}s` : "",
        fps: metrics.fps || null,
        detection_coverage_ratio: metrics.detection_coverage_ratio ?? null,
        mean_landmark_visibility: metrics.mean_landmark_visibility ?? null,
        quality_tier: metrics.quality_tier || null,
        original_video_url: fs.existsSync(origPath)
          ? `/api/dataset-video/${actionFolder}/${encodeURIComponent(row.filename)}`
          : null,
        pose_video_url: overlayExists ? `/api/pose-video/dataset/${vid}` : null,
        landmarks_url: landmarksExists ? `/api/analytics/pose-landmarks/dataset/${vid}` : null,
      });
    }

    return res.status(200).json({
      success: true,
      uploaded,
      dataset,
    });
  });
};

function parseLandmarksCsv(csvPath, fpsFallback = 30) {
  const raw = fs.readFileSync(csvPath, "utf-8").replace(/^\uFEFF/, "");
  const lines = raw.split(/\r?\n/);
  if (lines.length < 2) {
    return { fps: fpsFallback, frameCount: 0, frames: {} };
  }
  const frames = {};
  let maxFrame = 0;
  for (let i = 1; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line) continue;
    const parts = line.split(",");
    if (parts.length < 8) continue;
    const frameIdx = Number(parts[0]);
    const lmIdx = Number(parts[2]);
    const x = Number(parts[4]);
    const y = Number(parts[5]);
    const vis = Number(parts[7]);
    if (!Number.isFinite(frameIdx) || !Number.isFinite(lmIdx) || lmIdx < 0 || lmIdx > 32) {
      continue;
    }
    if (!frames[frameIdx]) {
      frames[frameIdx] = new Array(33).fill(null);
    }
    frames[frameIdx][lmIdx] = [
      Math.round(x * 10000) / 10000,
      Math.round(y * 10000) / 10000,
      Math.round(vis * 1000) / 1000,
    ];
    if (frameIdx > maxFrame) maxFrame = frameIdx;
  }
  return {
    fps: fpsFallback,
    frameCount: maxFrame + 1,
    frames,
  };
}

// GET /api/analytics/pose-landmarks/:source/:id
const getPoseLandmarks = (req, res) => {
  const source = String(req.params.source || "");
  const id = String(req.params.id || "");

  let csvPath = null;
  let fps = 30;
  let width = null;
  let height = null;

  if (source === "uploaded" && /^\d+$/.test(id)) {
    const researchDir = path.join(ANALYSIS_OUTPUTS_ROOT, `analysis_${id}`, "research");
    csvPath = path.join(researchDir, "pose_landmarks.csv");
    const reportJson = safeReadJson(path.join(ANALYSIS_OUTPUTS_ROOT, `analysis_${id}`, "judge_report.json"));
    const techJson = safeReadJson(path.join(researchDir, "technical_metrics.json"));
    const meta = reportJson?.video_metadata || techJson?.validation?.metadata || {};
    fps = Number(meta.fps) || 30;
    width = meta.width || null;
    height = meta.height || null;
  } else if (source === "dataset" && /^[MD]\d{2}$/.test(id)) {
    const rerunDir = fs.existsSync(RERUN_PROCESSED_DIR)
      ? fs.readdirSync(RERUN_PROCESSED_DIR).find((d) => d.startsWith(`${id}_`))
      : null;
    const origDir = fs.existsSync(ORIG_PROCESSED_DIR)
      ? fs.readdirSync(ORIG_PROCESSED_DIR).find((d) => d.startsWith(`${id}_`))
      : null;
    const folder = rerunDir
      ? path.join(RERUN_PROCESSED_DIR, rerunDir)
      : origDir
        ? path.join(ORIG_PROCESSED_DIR, origDir)
        : null;
    if (folder) {
      csvPath = path.join(folder, "pose_landmarks.csv");
    }
    const researchSummary = safeReadJson(RERUN_RESEARCH_JSON) || [];
    const m = researchSummary.find((item) => item.video_id === id);
    fps = Number(m?.fps) || 30;
  } else {
    return res.status(400).json({ success: false, message: "Invalid landmark request." });
  }

  if (!csvPath || !fs.existsSync(csvPath)) {
    return res.status(404).json({ success: false, message: "Pose landmarks CSV not found." });
  }

  try {
    const parsed = parseLandmarksCsv(csvPath, fps);
    return res.status(200).json({
      success: true,
      fps: parsed.fps,
      width,
      height,
      frameCount: parsed.frameCount,
      frames: parsed.frames,
    });
  } catch (err) {
    console.error("Error parsing landmarks CSV:", err);
    return res.status(500).json({ success: false, message: "Unable to parse pose landmarks." });
  }
};

function scanPoleClips(subFolder) {
  const dir = path.join(POLE_DATA_DIR, subFolder);
  if (!fs.existsSync(dir)) return [];
  return fs
    .readdirSync(dir)
    .filter((f) => /\.(mp4|mov|avi|mkv)$/i.test(f))
    .map((filename) => {
      const stat = fs.statSync(path.join(dir, filename));
      return {
        filename,
        category: subFolder === "mounts" ? "Mount" : "Dismount",
        size_mb: Number((stat.size / (1024 * 1024)).toFixed(2)),
      };
    });
}

// GET /api/analytics/research-insights
const getResearchInsights = (req, res) => {
  const inventory = parseSimpleCsv(ROPE_INVENTORY_CSV);
  const researchSummary = safeReadJson(RERUN_RESEARCH_JSON) || [];
  const cop = safeReadJson(COP_REF_JSON) || {};

  const graphsByVideo = {};
  if (fs.existsSync(GRAPHS_DIR)) {
    for (const vid of fs.readdirSync(GRAPHS_DIR)) {
      const vDir = path.join(GRAPHS_DIR, vid);
      if (!fs.statSync(vDir).isDirectory()) continue;
      const pngs = fs.readdirSync(vDir).filter((f) => f.endsWith(".png"));
      if (pngs.length > 0) {
        graphsByVideo[vid] = pngs.map((file) => ({
          name: file.replace(".png", "").replace(/_/g, " "),
          url: `/api/research-graphs/${encodeURIComponent(vid)}/${encodeURIComponent(file)}`,
        }));
      }
    }
  }

  const poleMounts = scanPoleClips("mounts");
  const poleDismounts = scanPoleClips("dismounts");

  const sql = `
    SELECT v.apparatus, v.movement_type, a.analysis_status, COUNT(*) AS count
    FROM videos v
    LEFT JOIN analyses a ON a.video_id = v.id
    GROUP BY v.apparatus, v.movement_type, a.analysis_status
  `;

  db.query(sql, (err, mysqlRows) => {
    const mysqlApparatusBreakdown = err ? [] : mysqlRows;

    return res.status(200).json({
      success: true,
      copReferenceSummary: {
        document: cop.reference?.document || "MFI Code of Points",
        edition: cop.reference?.edition || "November 2022",
        ropeMounts: cop.apparatus?.rope?.mounts?.length || 0,
        ropeDismounts: cop.apparatus?.rope?.dismounts?.length || 0,
        poleMounts: cop.apparatus?.pole?.mounts?.length || 0,
        poleDismounts: cop.apparatus?.pole?.dismounts?.length || 0,
        executionCriteriaCount: cop.execution_criteria?.length || 0,
        minorDeductionRulesCount: cop.minor_execution_deductions?.length || 0,
      },
      inventory,
      researchMetrics: researchSummary,
      graphsByVideo,
      poleDatasetSummary: {
        experimental: true,
        mountsCount: poleMounts.length,
        dismountsCount: poleDismounts.length,
        totalClips: poleMounts.length + poleDismounts.length,
        clips: [...poleMounts, ...poleDismounts],
      },
      mysqlApparatusBreakdown,
      researchBoundaryNote:
        "All Rope metrics reflect verified execution on the 8 active Rope videos. Pole Mallakhamb clips are unlabelled raw reference clips marked Experimental; no fabricated accuracy, recall, or official competition scores are reported.",
    });
  });
};

module.exports = {
  getAnalyticsOverview,
  getPoseVisualizations,
  getPoseLandmarks,
  getResearchInsights,
};
