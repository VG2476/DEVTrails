-- Money is DECIMAL rupees. Times are UTC. Dates are Indian calendar days.

CREATE TABLE admins (
  id            CHAR(36) PRIMARY KEY,
  email         VARCHAR(190) NOT NULL UNIQUE,
  password_hash VARCHAR(100) NOT NULL,
  name          VARCHAR(80) NOT NULL,
  role          ENUM('admin','demo') NOT NULL DEFAULT 'demo',
  created_at    DATETIME(3) NOT NULL
);

CREATE TABLE plans (
  code         VARCHAR(10) PRIMARY KEY,
  name         VARCHAR(40) NOT NULL,
  weekly_price DECIMAL(8,2) NOT NULL CHECK (weekly_price > 0),
  coverage_pct TINYINT UNSIGNED NOT NULL CHECK (coverage_pct BETWEEN 1 AND 100)
);

CREATE TABLE zones (
  pincode            CHAR(6) PRIMARY KEY,
  area               VARCHAR(80) NOT NULL,
  city               VARCHAR(40) NOT NULL,
  state              VARCHAR(40) NOT NULL,
  lat                DECIMAL(8,5) NOT NULL,
  lng                DECIMAL(8,5) NOT NULL,
  last_checked_at    DATETIME(3) NULL,
  weather_down_since DATETIME(3) NULL,
  KEY ix_zones_city (city)
);

CREATE TABLE workers (
  id               CHAR(36) PRIMARY KEY,
  phone            VARCHAR(16) NOT NULL UNIQUE,
  name             VARCHAR(80) NOT NULL,
  platform         ENUM('zomato','swiggy') NOT NULL,
  shift            ENUM('morning','day','night','flexible') NOT NULL,
  language         ENUM('en','kn','hi','ta','te') NOT NULL DEFAULT 'en',
  upi_id           VARCHAR(100) NOT NULL,
  id_masked        VARCHAR(20) NOT NULL,
  gig_score        DECIMAL(5,2) NOT NULL DEFAULT 80 CHECK (gig_score BETWEEN 0 AND 100),
  status           ENUM('active','held','suspended') NOT NULL DEFAULT 'active',
  device_id        VARCHAR(64) NULL,
  signup_network   CHAR(64) NULL,
  is_sample        BOOLEAN NOT NULL DEFAULT FALSE,
  created_at       DATETIME(3) NOT NULL,
  KEY ix_workers_device (device_id),
  KEY ix_workers_network (signup_network, created_at)
);

CREATE TABLE worker_pincodes (
  worker_id CHAR(36) NOT NULL,
  pincode   CHAR(6) NOT NULL,
  position  TINYINT UNSIGNED NOT NULL,
  PRIMARY KEY (worker_id, pincode),
  UNIQUE KEY uq_worker_position (worker_id, position),
  KEY ix_wp_pincode (pincode),
  CONSTRAINT fk_wp_worker FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE,
  CONSTRAINT fk_wp_zone FOREIGN KEY (pincode) REFERENCES zones(pincode)
);

-- coverage_pct is copied from the plan at purchase: later plan edits must not
-- change cover a worker has already paid for.
CREATE TABLE policies (
  id             CHAR(36) PRIMARY KEY,
  worker_id      CHAR(36) NOT NULL,
  plan_code      VARCHAR(10) NOT NULL,
  week_start     DATE NOT NULL,
  coverage_pct   TINYINT UNSIGNED NOT NULL,
  premium        DECIMAL(8,2) NOT NULL CHECK (premium > 0),
  status         ENUM('unpaid','active','expired','cancelled') NOT NULL DEFAULT 'unpaid',
  covers_from    DATETIME(3) NOT NULL,
  covers_until   DATETIME(3) NOT NULL,
  reminders_sent TINYINT UNSIGNED NOT NULL DEFAULT 0,
  created_at     DATETIME(3) NOT NULL,
  UNIQUE KEY uq_policy_week (worker_id, week_start),
  KEY ix_policy_cover (status, covers_from, covers_until),
  CONSTRAINT ck_policy_dates CHECK (covers_until > covers_from),
  CONSTRAINT fk_policy_worker FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE,
  CONSTRAINT fk_policy_plan FOREIGN KEY (plan_code) REFERENCES plans(code)
);

CREATE TABLE premium_payments (
  id        CHAR(36) PRIMARY KEY,
  policy_id CHAR(36) NOT NULL UNIQUE,
  amount    DECIMAL(8,2) NOT NULL CHECK (amount > 0),
  reference VARCHAR(64) NOT NULL UNIQUE,
  paid_at   DATETIME(3) NOT NULL,
  KEY ix_premium_paid (paid_at),
  CONSTRAINT fk_premium_policy FOREIGN KEY (policy_id) REFERENCES policies(id) ON DELETE CASCADE
);

-- What each worker earned per day; the baseline is the median of these.
CREATE TABLE work_days (
  worker_id CHAR(36) NOT NULL,
  work_date DATE NOT NULL,
  earnings  DECIMAL(8,2) NOT NULL CHECK (earnings >= 0),
  PRIMARY KEY (worker_id, work_date),
  CONSTRAINT fk_wd_worker FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE
);

-- festival: that week is left out of baselines. scheduled: known in advance, not covered.
CREATE TABLE calendar_events (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  kind       ENUM('festival','scheduled') NOT NULL,
  name       VARCHAR(120) NOT NULL,
  city       VARCHAR(40) NOT NULL DEFAULT '*',
  start_date DATE NOT NULL,
  end_date   DATE NOT NULL,
  UNIQUE KEY uq_calendar (kind, name, city, start_date),
  CONSTRAINT ck_calendar CHECK (end_date >= start_date)
);

CREATE TABLE app_settings (
  name       VARCHAR(60) PRIMARY KEY,
  value      JSON NOT NULL,
  updated_at DATETIME(3) NOT NULL
);
