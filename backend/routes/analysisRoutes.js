const express = require("express");
const router = express.Router();

const {
  startAnalysis,
  listAnalyses,
  getAnalysisById,
  submitJudgeReview,
} = require("../controllers/analysisController");

// List all analyses
router.get("/", listAnalyses);

// Create a new analysis and launch AI asynchronously
router.post("/start", startAnalysis);

// Get analysis details
router.get("/:id", getAnalysisById);

// Save human judge decision & notes
router.post("/:id/review", submitJudgeReview);

module.exports = router;
