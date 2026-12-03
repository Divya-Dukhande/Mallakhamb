
const express = require("express");
const router = express.Router();

const upload = require("../middleware/uploadMiddleware");
const { uploadVideo } = require("../controllers/videoController");

router.post("/upload", upload.single("video"), uploadVideo);

module.exports = router;
