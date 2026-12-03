const db = require("../config/database");

const getDashboardStats = (req, res) => {
  const sql = `
    SELECT
      (SELECT COUNT(*) FROM videos) AS totalVideos,

      (
        SELECT COUNT(*)
        FROM analyses
        WHERE analysis_status = 'completed'
      ) AS aiAnalyses,

      (
        SELECT COUNT(*)
        FROM reviews
        WHERE status <> 'Pending'
      ) AS judgeReviews,

      (
        SELECT COUNT(*)
        FROM analyses a
        LEFT JOIN reviews r ON r.analysis_id = a.id
        WHERE a.analysis_status = 'completed'
        AND (r.id IS NULL OR r.status = 'Pending')
      ) AS pendingReviews
  `;

  db.query(sql, (err, results) => {
    if (err) {
      console.error("Dashboard statistics error:", err);

      return res.status(500).json({
        success: false,
        message: "Unable to retrieve dashboard statistics.",
      });
    }

    return res.status(200).json({
      success: true,
      stats: results[0],
    });
  });
};

module.exports = { getDashboardStats };
