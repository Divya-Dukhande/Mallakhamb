
const fs = require("fs");
const db = require("../config/database");
const path = require("path");

const uploadVideo = (req, res) => {
  try {
    if (!req.file) {
      return res.status(400).json({
        success: false,
        message: "Please upload a video.",
      });
    }

    if (!req.file.size || req.file.size <= 0) {
      fs.unlink(req.file.path, () => {});
      return res.status(400).json({
        success: false,
        message: "Uploaded video file is empty.",
      });
    }

    const movement_type = String(req.body.movement_type || "auto").trim().toLowerCase();
    const apparatus = String(req.body.apparatus || "rope").trim().toLowerCase();
    const declared_element = req.body.declared_element
      ? String(req.body.declared_element).trim()
      : null;

    if (!["mount", "dismount", "auto"].includes(movement_type)) {
      fs.unlink(req.file.path, () => {});
      return res.status(400).json({
        success: false,
        message: "Select Mount, Dismount, or Auto-detect.",
      });
    }

    if (!["rope", "pole"].includes(apparatus)) {
      fs.unlink(req.file.path, () => {});
      return res.status(400).json({
        success: false,
        message: "Apparatus must be Rope or Pole.",
      });
    }

    const originalFilename = req.file.originalname;
    const storedFilename = req.file.filename;
    const filePath = path
      .relative(path.join(__dirname, ".."), req.file.path)
      .replace(/\\/g, "/");

    const sql = `
      INSERT INTO videos
      (original_filename, stored_filename, file_path, movement_type, apparatus, declared_element)
      VALUES (?, ?, ?, ?, ?, ?)
    `;

    db.query(
      sql,
      [
        originalFilename,
        storedFilename,
        filePath,
        movement_type,
        apparatus,
        declared_element,
      ],
      (err, result) => {
        if (err) {
          console.error("Video database error:", err);
          fs.unlink(req.file.path, () => {});

          return res.status(500).json({
            success: false,
            message: "Failed to save video details.",
          });
        }

        return res.status(201).json({
          success: true,
          message: "Video uploaded successfully!",
          video: {
            id: result.insertId,
            original_filename: originalFilename,
            stored_filename: storedFilename,
            movement_type,
            apparatus,
            declared_element,
            file_path: filePath,
            video_url: `/uploads/${storedFilename}`,
          },
        });
      }
    );
  } catch (error) {
    console.error("Upload error:", error);

    return res.status(500).json({
      success: false,
      message: "Video upload failed.",
    });
  }
};

module.exports = { uploadVideo };
