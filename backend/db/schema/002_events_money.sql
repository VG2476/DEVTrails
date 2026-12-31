CREATE TABLE dci_logs (
  id             BIGINT AUTO_INCREMENT PRIMARY KEY,
  pincode        CHAR(6) NOT NULL,
  score          TINYINT UNSIGNED NOT NULL CHECK (score <= 100),
  severity       VARCHAR(12) NOT NULL,
  weather        TINYINT UNSIGNED NULL,
  aqi            TINYINT UNSIGNED NULL,
  heat           TINYINT UNSIGNED NULL,
  social         TINYINT UNSIGNED NULL,
  platform       TINYINT UNSIGNED NULL,
  official_alert BOOLEAN NOT NULL DEFAULT FALSE,
  signals_used   TINYINT UNSIGNED NOT NULL,
  is_simulated   BOOLEAN NOT NULL DEFAULT FALSE,
  detail         JSON NOT NULL,
  created_at     DATETIME(3) NOT NULL,
  KEY ix_dci_zone_time (pincode, created_at),
  KEY ix_dci_time (created_at),
  CONSTRAINT fk_dci_zone FOREIGN KEY (pincode) REFERENCES zones(pincode)
);

CREATE TABLE dci_events (
  id              BIGINT AUTO_INCREMENT PRIMARY KEY,
  pincode         CHAR(6) NOT NULL,
  kind            ENUM('disruption','outage') NOT NULL DEFAULT 'disruption',
  cause           VARCHAR(20) NOT NULL,
  peak_score      TINYINT UNSIGNED NOT NULL,
  started_at      DATETIME(3) NOT NULL,
  ended_at        DATETIME(3) NULL,
  last_checked_at DATETIME(3) NOT NULL,
  first_low_at    DATETIME(3) NULL,
  low_checks      TINYINT UNSIGNED NOT NULL DEFAULT 0,
  excluded_reason VARCHAR(160) NULL,
  is_simulated    BOOLEAN NOT NULL DEFAULT FALSE,
  -- NULLs never collide, so this allows many closed events but one open event per pincode.
  open_key        CHAR(6) AS (IF(ended_at IS NULL, pincode, NULL)) STORED,
  UNIQUE KEY uq_open_event (open_key),
  KEY ix_event_start (started_at),
  CONSTRAINT ck_event_dates CHECK (ended_at IS NULL OR ended_at >= started_at),
  CONSTRAINT fk_event_zone FOREIGN KEY (pincode) REFERENCES zones(pincode)
);

CREATE TABLE claims (
  id                CHAR(36) PRIMARY KEY,
  worker_id         CHAR(36) NOT NULL,
  event_id          BIGINT NOT NULL,
  policy_id         CHAR(36) NOT NULL,
  claim_date        DATE NOT NULL,
  status            ENUM('open','approved','review','blocked','not_payable') NOT NULL DEFAULT 'open',
  lost_minutes      SMALLINT UNSIGNED NULL,
  shift_minutes     SMALLINT UNSIGNED NULL,
  baseline          DECIMAL(10,2) NULL,
  multiplier        DECIMAL(5,3) NULL,
  multiplier_source ENUM('model','fallback') NULL,
  loss_amount       DECIMAL(10,2) NULL,
  limit_amount      DECIMAL(10,2) NULL,
  amount            DECIMAL(10,2) NULL CHECK (amount >= 0),
  fraud_score       DECIMAL(5,4) NULL,
  fraud_source      ENUM('model','rules') NULL,
  reasons           JSON NULL,
  review_due_at     DATETIME(3) NULL,
  created_at        DATETIME(3) NOT NULL,
  assessed_at       DATETIME(3) NULL,
  -- One claim per worker, event and day, whatever the code does.
  UNIQUE KEY uq_claim (worker_id, event_id, claim_date),
  KEY ix_claim_status (status, created_at),
  KEY ix_claim_day (claim_date),
  CONSTRAINT ck_claim_limit CHECK (amount IS NULL OR limit_amount IS NULL OR amount <= limit_amount),
  CONSTRAINT fk_claim_worker FOREIGN KEY (worker_id) REFERENCES workers(id),
  CONSTRAINT fk_claim_event FOREIGN KEY (event_id) REFERENCES dci_events(id),
  CONSTRAINT fk_claim_policy FOREIGN KEY (policy_id) REFERENCES policies(id)
);

-- 'main' is what is paid at once. 'balance' is the held half of a reviewed claim.
CREATE TABLE payouts (
  id              CHAR(36) PRIMARY KEY,
  claim_id        CHAR(36) NOT NULL,
  part            ENUM('main','balance') NOT NULL DEFAULT 'main',
  amount          DECIMAL(10,2) NOT NULL CHECK (amount > 0),
  upi_id          VARCHAR(100) NOT NULL,
  status          ENUM('queued','sending','paid','retrying','on_hold','lapsed') NOT NULL DEFAULT 'queued',
  gateway         VARCHAR(20) NULL,
  gateway_ref     VARCHAR(64) NULL UNIQUE,
  attempts        TINYINT UNSIGNED NOT NULL DEFAULT 0,
  last_error      VARCHAR(200) NULL,
  next_attempt_at DATETIME(3) NULL,
  hold_until      DATETIME(3) NULL,
  created_at      DATETIME(3) NOT NULL,
  updated_at      DATETIME(3) NOT NULL,
  paid_at         DATETIME(3) NULL,
  UNIQUE KEY uq_payout (claim_id, part),
  KEY ix_payout_status (status, updated_at),
  KEY ix_payout_paid (paid_at),
  CONSTRAINT ck_payout_paid CHECK (status <> 'paid' OR (paid_at IS NOT NULL AND gateway_ref IS NOT NULL)),
  CONSTRAINT fk_payout_claim FOREIGN KEY (claim_id) REFERENCES claims(id)
);

CREATE TABLE payout_attempts (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  payout_id   CHAR(36) NOT NULL,
  attempt_no  TINYINT UNSIGNED NOT NULL,
  outcome     ENUM('paid','failed','unknown') NOT NULL,
  detail      VARCHAR(200) NULL,
  created_at  DATETIME(3) NOT NULL,
  KEY ix_attempt_payout (payout_id),
  CONSTRAINT fk_attempt_payout FOREIGN KEY (payout_id) REFERENCES payouts(id)
);

-- The mock gateway's own books: it stands in for an outside bank, so nothing links to it.
CREATE TABLE mock_transfers (
  idempotency_key VARCHAR(64) PRIMARY KEY,
  reference       VARCHAR(64) NOT NULL UNIQUE,
  upi_id          VARCHAR(100) NOT NULL,
  amount          DECIMAL(10,2) NOT NULL,
  created_at      DATETIME(3) NOT NULL
);

CREATE TABLE audit_log (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  table_name VARCHAR(40) NOT NULL,
  row_id     VARCHAR(40) NOT NULL,
  old_status VARCHAR(20) NULL,
  new_status VARCHAR(20) NOT NULL,
  amount     DECIMAL(10,2) NULL,
  created_at DATETIME(3) NOT NULL DEFAULT (UTC_TIMESTAMP(3)),
  KEY ix_audit_row (table_name, row_id)
);

CREATE TRIGGER trg_payout_created AFTER INSERT ON payouts FOR EACH ROW
  INSERT INTO audit_log (table_name, row_id, old_status, new_status, amount)
  VALUES ('payouts', NEW.id, NULL, NEW.status, NEW.amount);

CREATE TRIGGER trg_payout_changed AFTER UPDATE ON payouts FOR EACH ROW
  INSERT INTO audit_log (table_name, row_id, old_status, new_status, amount)
  SELECT 'payouts', NEW.id, OLD.status, NEW.status, NEW.amount
  FROM DUAL WHERE OLD.status <> NEW.status;

CREATE TRIGGER trg_claim_changed AFTER UPDATE ON claims FOR EACH ROW
  INSERT INTO audit_log (table_name, row_id, old_status, new_status, amount)
  SELECT 'claims', NEW.id, OLD.status, NEW.status, NEW.amount
  FROM DUAL WHERE OLD.status <> NEW.status;
