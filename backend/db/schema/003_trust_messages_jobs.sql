CREATE TABLE telemetry_pings (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  worker_id  CHAR(36) NOT NULL,
  lat        DECIMAL(8,5) NOT NULL,
  lng        DECIMAL(8,5) NOT NULL,
  pincode    CHAR(6) NULL,
  network    CHAR(64) NULL,
  is_mocked  BOOLEAN NOT NULL DEFAULT FALSE,
  created_at DATETIME(3) NOT NULL,
  KEY ix_ping_worker_time (worker_id, created_at),
  KEY ix_ping_zone_time (pincode, created_at),
  CONSTRAINT fk_ping_worker FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE
);

-- Time between START and STOP.
CREATE TABLE work_sessions (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  worker_id  CHAR(36) NOT NULL,
  started_at DATETIME(3) NOT NULL,
  ended_at   DATETIME(3) NULL,
  open_key   CHAR(36) AS (IF(ended_at IS NULL, worker_id, NULL)) VIRTUAL,
  UNIQUE KEY uq_open_session (open_key),
  KEY ix_session_worker (worker_id, started_at),
  CONSTRAINT fk_session_worker FOREIGN KEY (worker_id) REFERENCES workers(id)
);

CREATE TABLE fraud_flags (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  worker_id  CHAR(36) NOT NULL,
  claim_id   CHAR(36) NULL,
  rule       VARCHAR(40) NOT NULL,
  severity   ENUM('info','review','block') NOT NULL,
  detail     VARCHAR(255) NOT NULL,
  created_at DATETIME(3) NOT NULL,
  UNIQUE KEY uq_flag (claim_id, rule),
  KEY ix_flag_worker (worker_id, created_at),
  CONSTRAINT fk_flag_worker FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE,
  CONSTRAINT fk_flag_claim FOREIGN KEY (claim_id) REFERENCES claims(id) ON DELETE CASCADE
);

CREATE TABLE appeals (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  worker_id   CHAR(36) NOT NULL,
  claim_id    CHAR(36) NOT NULL UNIQUE,
  reason      VARCHAR(500) NOT NULL,
  status      ENUM('open','accepted','rejected') NOT NULL DEFAULT 'open',
  created_at  DATETIME(3) NOT NULL,
  due_at      DATETIME(3) NOT NULL,
  decided_at  DATETIME(3) NULL,
  decided_by  VARCHAR(190) NULL,
  KEY ix_appeal_status (status, due_at),
  CONSTRAINT fk_appeal_worker FOREIGN KEY (worker_id) REFERENCES workers(id),
  CONSTRAINT fk_appeal_claim FOREIGN KEY (claim_id) REFERENCES claims(id) ON DELETE CASCADE
);

-- A worker asking to move their account to a new phone number.
CREATE TABLE phone_changes (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  worker_id  CHAR(36) NOT NULL,
  new_phone  VARCHAR(16) NOT NULL,
  status     ENUM('open','approved','rejected') NOT NULL DEFAULT 'open',
  created_at DATETIME(3) NOT NULL,
  decided_by VARCHAR(190) NULL,
  KEY ix_phone_change (status),
  CONSTRAINT fk_phone_worker FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE
);

CREATE TABLE activity_log (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  actor      VARCHAR(190) NOT NULL,
  action     VARCHAR(60) NOT NULL,
  detail     VARCHAR(500) NOT NULL DEFAULT '',
  created_at DATETIME(3) NOT NULL,
  KEY ix_activity_time (created_at)
);

CREATE TABLE messages (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  worker_id   CHAR(36) NULL,
  phone       VARCHAR(16) NOT NULL,
  direction   ENUM('in','out') NOT NULL,
  channel     VARCHAR(12) NOT NULL,
  kind        VARCHAR(40) NOT NULL,
  body        TEXT NOT NULL,
  buttons     JSON NULL,
  status      ENUM('queued','sent','delivered','read','failed') NOT NULL,
  dedupe_key  VARCHAR(100) NULL UNIQUE,
  error       VARCHAR(200) NULL,
  created_at  DATETIME(3) NOT NULL,
  KEY ix_message_phone (phone, id),
  KEY ix_message_status (status, created_at)
);

-- The simulator's "phone offline" switch.
CREATE TABLE simulator_phones (
  phone      VARCHAR(16) PRIMARY KEY,
  is_offline BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE share_tokens (
  token_hash CHAR(64) PRIMARY KEY,
  worker_id  CHAR(36) NOT NULL,
  page       ENUM('profile','status','history','start') NOT NULL,
  expires_at DATETIME(3) NOT NULL,
  revoked_at DATETIME(3) NULL,
  created_at DATETIME(3) NOT NULL,
  KEY ix_share_worker (worker_id),
  CONSTRAINT fk_share_worker FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE
);

-- Fallback copies used when Redis is down. Only hashes are stored.
CREATE TABLE login_codes (
  phone      VARCHAR(16) PRIMARY KEY,
  code_hash  CHAR(64) NOT NULL,
  tries      TINYINT UNSIGNED NOT NULL DEFAULT 0,
  expires_at DATETIME(3) NOT NULL
);

CREATE TABLE sessions (
  token_hash   CHAR(64) PRIMARY KEY,
  subject_id   CHAR(36) NOT NULL,
  subject_role ENUM('admin','demo','worker') NOT NULL,
  expires_at   DATETIME(3) NOT NULL,
  revoked_at   DATETIME(3) NULL,
  KEY ix_session_subject (subject_id)
);

CREATE TABLE onboarding_states (
  phone      VARCHAR(16) PRIMARY KEY,
  state      JSON NOT NULL,
  expires_at DATETIME(3) NOT NULL
);

-- Jobs are saved here in the same transaction as the data they are about,
-- then forwarded to Redis Streams. If Redis is down, workers read this table.
CREATE TABLE outbox (
  id           BIGINT AUTO_INCREMENT PRIMARY KEY,
  topic        VARCHAR(20) NOT NULL,
  job          VARCHAR(40) NOT NULL,
  payload      JSON NOT NULL,
  dedupe_key   VARCHAR(120) NULL UNIQUE,
  status       ENUM('pending','queued','done','dead') NOT NULL DEFAULT 'pending',
  attempts     TINYINT UNSIGNED NOT NULL DEFAULT 0,
  available_at DATETIME(3) NOT NULL,
  locked_until DATETIME(3) NULL,
  last_error   VARCHAR(300) NULL,
  created_at   DATETIME(3) NOT NULL,
  updated_at   DATETIME(3) NOT NULL,
  KEY ix_outbox_ready (status, available_at),
  KEY ix_outbox_stuck (status, updated_at)
);

CREATE TABLE processed_webhooks (
  event_id    VARCHAR(100) PRIMARY KEY,
  received_at DATETIME(3) NOT NULL
);

CREATE TABLE heartbeats (
  name    VARCHAR(80) PRIMARY KEY,
  kind    ENUM('api','worker','scheduler') NOT NULL,
  detail  VARCHAR(100) NOT NULL DEFAULT '',
  seen_at DATETIME(3) NOT NULL
);

CREATE VIEW v_worker_summary AS
SELECT w.id, w.name, w.phone, w.platform, w.shift, w.language, w.gig_score, w.status, w.is_sample,
       w.created_at, z.pincode, z.area, z.city,
       COALESCE(c.claims, 0) AS claims, COALESCE(c.paid, 0) AS total_paid
FROM workers w
LEFT JOIN worker_pincodes wp ON wp.worker_id = w.id AND wp.position = 1
LEFT JOIN zones z ON z.pincode = wp.pincode
LEFT JOIN (
  SELECT c.worker_id, COUNT(DISTINCT c.id) AS claims, SUM(IF(p.status = 'paid', p.amount, 0)) AS paid
  FROM claims c LEFT JOIN payouts p ON p.claim_id = c.id
  GROUP BY c.worker_id
) c ON c.worker_id = w.id;

CREATE VIEW v_daily_money AS
SELECT day, SUM(premiums) AS premiums, SUM(payouts) AS payouts, SUM(payout_count) AS payout_count
FROM (
  SELECT DATE(DATE_ADD(paid_at, INTERVAL 330 MINUTE)) AS day, amount AS premiums, 0 AS payouts, 0 AS payout_count
  FROM premium_payments
  UNION ALL
  SELECT DATE(DATE_ADD(paid_at, INTERVAL 330 MINUTE)), 0, amount, 1 FROM payouts WHERE status = 'paid'
) m GROUP BY day;
