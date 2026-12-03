
const multer = require("multer");
const path = require("path");
const fs = require("fs");

// Upload folder path
const uploadDirectory = path.join(__dirname, "..", "uploads");

// Create uploads folder automatically
if (!fs.existsSync(uploadDirectory)) {
  fs.mkdirSync(uploadDirectory, { recursive: true });
}

// Configure storage
const storage = multer.diskStorage({
  destination: (req, file, cb) => {
    cb(null, uploadDirectory);
  },

  filename: (req, file, cb) => {
    const uniqueName =
      Date.now() +
      "-" +
      Math.round(Math.random() * 1e9) +
      path.extname(file.originalname);

    cb(null, uniqueName);
  },
});

const SUPPORTED_VIDEO_EXTS = new Set([
  ".mp4",
  ".mov",
  ".avi",
  ".mkv",
  ".webm",
  ".m4v",
]);

// Validate video file
const fileFilter = (req, file, cb) => {
  const ext = path.extname(file.originalname || "").toLowerCase();
  if (
    (file.mimetype && file.mimetype.startsWith("video/")) ||
    SUPPORTED_VIDEO_EXTS.has(ext)
  ) {
    cb(null, true);
  } else {
    cb(new Error("Only valid video files (.mp4, .mov, .avi, .mkv, .webm) are allowed!"), false);
  }
};

// Multer configuration
const upload = multer({
  storage: storage,
  fileFilter: fileFilter,
  limits: {
    fileSize: 500 * 1024 * 1024, // Maximum 500 MB
  },
});

module.exports = upload;
