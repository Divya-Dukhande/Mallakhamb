
const mysql = require("mysql2");

const dbConfig = {
  host: process.env.DB_HOST || "localhost",
  port: Number(process.env.DB_PORT || 3306),
  user: process.env.DB_USER || "root",
  password: process.env.DB_PASSWORD,
  database: process.env.DB_NAME || "mallakhamb_db",
  waitForConnections: true,
  connectionLimit: 10,
  queueLimit: 0,
  allowPublicKeyRetrieval: true,
};

const pool = mysql.createPool(dbConfig);
const promisePool = pool.promise();

async function ensureTablesExist() {
  const statements = [
    `CREATE TABLE IF NOT EXISTS videos (
      id INT AUTO_INCREMENT PRIMARY KEY,
      original_filename VARCHAR(255) NOT NULL,
      stored_filename VARCHAR(255) NOT NULL,
      file_path VARCHAR(500) NOT NULL,
      movement_type VARCHAR(32) NOT NULL,
      apparatus VARCHAR(32) NOT NULL DEFAULT 'rope',
      declared_element VARCHAR(255) NULL,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )`,

    `CREATE TABLE IF NOT EXISTS analyses (
      id INT AUTO_INCREMENT PRIMARY KEY,
      video_id INT NOT NULL,
      analysis_status VARCHAR(32) NOT NULL DEFAULT 'pending',
      result_json LONGTEXT NULL,
      error_message TEXT NULL,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
      completed_at TIMESTAMP NULL,
      CONSTRAINT fk_analyses_video
        FOREIGN KEY (video_id) REFERENCES videos(id) ON DELETE CASCADE
    )`,

    `CREATE TABLE IF NOT EXISTS reviews (
      id INT AUTO_INCREMENT PRIMARY KEY,
      analysis_id INT NOT NULL UNIQUE,
      status VARCHAR(40) NOT NULL DEFAULT 'Pending',
      confirmed_element VARCHAR(255) NULL,
      judge_comments TEXT NULL,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
      CONSTRAINT fk_reviews_analysis
        FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE CASCADE
    )`,
  ];

  for (const sql of statements) {
    await promisePool.query(sql);
  }

  // Migrate older `videos` table schema non-destructively if columns differ
  const [videoCols] = await promisePool.query("SHOW COLUMNS FROM videos");
  const videoColMap = new Map(videoCols.map((c) => [c.Field, c]));
  const movementCol = videoColMap.get("movement_type");
  if (movementCol && /^enum\(/i.test(movementCol.Type)) {
    await promisePool.query(
      "ALTER TABLE videos MODIFY COLUMN movement_type VARCHAR(32) NOT NULL"
    );
  }
  if (!videoColMap.has("apparatus")) {
    await promisePool.query(
      "ALTER TABLE videos ADD COLUMN apparatus VARCHAR(32) NOT NULL DEFAULT 'rope'"
    );
  }
  if (!videoColMap.has("declared_element")) {
    await promisePool.query(
      "ALTER TABLE videos ADD COLUMN declared_element VARCHAR(255) NULL"
    );
  }
  if (!videoColMap.has("created_at")) {
    await promisePool.query(
      "ALTER TABLE videos ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP"
    );
  }

  // Migrate older `reviews` table schema non-destructively if columns/index differ
  const [reviewCols] = await promisePool.query("SHOW COLUMNS FROM reviews");
  const reviewColNames = new Set(reviewCols.map((c) => c.Field));
  if (!reviewColNames.has("status")) {
    await promisePool.query(
      "ALTER TABLE reviews ADD COLUMN status VARCHAR(40) NOT NULL DEFAULT 'Pending'"
    );
  }
  if (!reviewColNames.has("confirmed_element")) {
    await promisePool.query(
      "ALTER TABLE reviews ADD COLUMN confirmed_element VARCHAR(255) NULL"
    );
  }
  if (!reviewColNames.has("created_at")) {
    await promisePool.query(
      "ALTER TABLE reviews ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP"
    );
  }
  if (!reviewColNames.has("updated_at")) {
    await promisePool.query(
      "ALTER TABLE reviews ADD COLUMN updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"
    );
  }

  const [reviewIndexes] = await promisePool.query(
    "SHOW INDEX FROM reviews WHERE Column_name = 'analysis_id' AND Non_unique = 0"
  );
  if (reviewIndexes.length === 0) {
    await promisePool.query(
      "ALTER TABLE reviews ADD UNIQUE KEY uq_reviews_analysis (analysis_id)"
    );
  }
}

const ready = (async () => {
  try {
    const connection = await promisePool.getConnection();

    console.log("MySQL database connected successfully!");

    connection.release();

    await ensureTablesExist();

    console.log("Database tables initialized successfully!");

    return true;
  } catch (error) {
    console.error("MySQL connection/schema initialization failed:", error.message);
    return false;
  }
})();

pool.ready = ready;

module.exports = pool;
