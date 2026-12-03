const express = require("express");
const router = express.Router();

const {
  getAnalyticsOverview,
  getPoseVisualizations,
  getPoseLandmarks,
  getResearchInsights,
} = require("../controllers/analyticsController");

router.get("/overview", getAnalyticsOverview);
router.get("/pose-visualizations", getPoseVisualizations);
router.get("/pose-landmarks/:source/:id", getPoseLandmarks);
router.get("/research-insights", getResearchInsights);

module.exports = router;
