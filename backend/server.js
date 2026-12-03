
const express = require("express");
const cors = require("cors");
const fs = require("fs");
const path = require("path");

// Load environment variables before importing database and AI services
require("dotenv").config({
  path: path.join(__dirname, ".env"),
});

console.log("Loading database...");

// Database connection
const db = require("./config/database");

// Import API routes
const videoRoutes = require("./routes/videoRoutes");
const analysisRoutes = require("./routes/analysisRoutes");
const dashboardRoutes = require("./routes/dashboardRoutes");
const analyticsRoutes = require("./routes/analyticsRoutes");

const { ANALYSIS_OUTPUTS_ROOT } = require("./services/aiService");

const AI_MODULE_ROOT = path.resolve(__dirname, "../ai_module");

console.log("Database module imported successfully");

const app = express();
const PORT = process.env.PORT || 5000;

// Middleware
app.use(cors());
app.use(express.json());

// Static video playback for uploaded performances
app.use(
  "/uploads",
  express.static(path.join(__dirname, "uploads"))
);

// Safe evidence frame endpoint
// URL: /api/evidence/analysis_<id>/<filename>
app.get(
  "/api/evidence/:analysisFolder/:filename",
  (req, res) => {
    const folder = String(req.params.analysisFolder || "");
    const file = path.basename(
      String(req.params.filename || "")
    );

    if (
      !/^analysis_\d+$/.test(folder) ||
      !/^[A-Za-z0-9_.-]+\.(jpg|jpeg|png)$/i.test(file)
    ) {
      return res.status(400).json({
        success: false,
        message: "Invalid evidence frame path.",
      });
    }

    const target = path.join(
      ANALYSIS_OUTPUTS_ROOT,
      folder,
      "evidence",
      file
    );

    if (!fs.existsSync(target)) {
      return res.status(404).json({
        success: false,
        message: "Evidence image not found.",
      });
    }

    return res.sendFile(target);
  }
);

// Safe pose overlay video streaming
// URL: /api/pose-video/:source/:id
app.get("/api/pose-video/:source/:id", (req, res) => {
  const source = String(req.params.source || "");
  const id = String(req.params.id || "");

  if (source === "uploaded" && /^\d+$/.test(id)) {
    const file = path.join(
      ANALYSIS_OUTPUTS_ROOT,
      `analysis_${id}`,
      "research",
      "pose_detected.mp4"
    );

    if (!fs.existsSync(file)) {
      return res.status(404).json({
        success: false,
        message: "Pose overlay video not found.",
      });
    }

    return res.sendFile(file);
  }

  if (source === "dataset" && /^[MD]\d{2}$/.test(id)) {
    const rerunRoot = path.join(
      AI_MODULE_ROOT,
      "outputs",
      "rope",
      "processed",
      "pose_detection_rerun"
    );

    const origRoot = path.join(
      AI_MODULE_ROOT,
      "outputs",
      "rope",
      "processed"
    );

    const rerunMatch = fs.existsSync(rerunRoot)
      ? fs.readdirSync(rerunRoot).find((d) =>
        d.startsWith(`${id}_`)
      )
      : null;

    const origMatch = fs.existsSync(origRoot)
      ? fs.readdirSync(origRoot).find((d) =>
        d.startsWith(`${id}_`)
      )
      : null;

    const target = rerunMatch
      ? path.join(
        rerunRoot,
        rerunMatch,
        "pose_detected.mp4"
      )
      : origMatch
        ? path.join(
          origRoot,
          origMatch,
          "pose_detected.mp4"
        )
        : null;

    if (!target || !fs.existsSync(target)) {
      return res.status(404).json({
        success: false,
        message: "Dataset pose video not found.",
      });
    }

    return res.sendFile(target);
  }

  return res.status(400).json({
    success: false,
    message: "Invalid pose video request.",
  });
});

// Safe Rope dataset original video streaming
app.get(
  "/api/dataset-video/:action/:filename",
  (req, res) => {
    const action = String(req.params.action || "");
    const filename = path.basename(
      String(req.params.filename || "")
    );

    if (!["mounts", "dismounts"].includes(action)) {
      return res.status(400).json({
        success: false,
        message: "Invalid dataset category.",
      });
    }

    const target = path.join(
      AI_MODULE_ROOT,
      "data",
      "rope",
      action,
      filename
    );

    if (!fs.existsSync(target)) {
      return res.status(404).json({
        success: false,
        message: "Dataset video not found.",
      });
    }

    return res.sendFile(target);
  }
);

// Safe research posture graph serving
app.get(
  "/api/research-graphs/:videoId/:file",
  (req, res) => {
    const videoId = String(req.params.videoId || "");
    const file = path.basename(
      String(req.params.file || "")
    );

    if (
      !/^[MD]\d{2}$/.test(videoId) ||
      !/^[A-Za-z0-9_.-]+\.png$/i.test(file)
    ) {
      return res.status(400).json({
        success: false,
        message: "Invalid graph request.",
      });
    }

    const target = path.join(
      AI_MODULE_ROOT,
      "outputs",
      "rope",
      "graphs",
      videoId,
      file
    );

    if (!fs.existsSync(target)) {
      return res.status(404).json({
        success: false,
        message: "Graph not found.",
      });
    }

    return res.sendFile(target);
  }
);

// Official Code of Points element list
app.get("/api/cop-elements", (req, res) => {
  const copPath = path.resolve(
    __dirname,
    "../ai_module/data/cop_reference.json"
  );

  if (!fs.existsSync(copPath)) {
    return res.status(404).json({
      success: false,
      message: "Code of Points reference file not found.",
    });
  }

  try {
    const cop = JSON.parse(
      fs.readFileSync(copPath, "utf-8")
    );

    return res.status(200).json({
      success: true,
      reference: cop.reference,
      apparatus: cop.apparatus,
    });
  } catch (err) {
    return res.status(500).json({
      success: false,
      message: "Unable to read Code of Points reference.",
    });
  }
});

// Health / root check
app.get("/", (req, res) => {
  res.send("Mallakhamb Backend is Running!");
});

// API Routes
app.use("/api/videos", videoRoutes);
app.use("/api/analysis", analysisRoutes);
app.use("/api/dashboard", dashboardRoutes);
app.use("/api/analytics", analyticsRoutes);

// Multer & server error handler
app.use((err, req, res, next) => {
  console.error("Unhandled server error:", err.message);

  if (
    err.name === "MulterError" ||
    /only valid video/i.test(err.message)
  ) {
    return res.status(400).json({
      success: false,
      message: err.message,
    });
  }

  return res.status(500).json({
    success: false,
    message: err.message || "Internal server error.",
  });
});

// Handle unknown routes
app.use((req, res) => {
  res.status(404).json({
    success: false,
    message: "API route not found.",
  });
});

// Start server
app.listen(PORT, () => {
  console.log(
    `Server running on http://localhost:${PORT}`
  );
});

module.exports = { app, db };
