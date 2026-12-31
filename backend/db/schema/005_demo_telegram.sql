CREATE TABLE demo_runs (
  id         CHAR(36) PRIMARY KEY,
  pincode    CHAR(6) NOT NULL,
  kind       ENUM('storm','heatwave','smog','curfew') NOT NULL,
  starts_at  DATETIME(3) NOT NULL,
  ends_at    DATETIME(3) NOT NULL,
  steps_done TINYINT UNSIGNED NOT NULL DEFAULT 0,
  event_id   BIGINT NULL,
  created_at DATETIME(3) NOT NULL,
  KEY ix_demo_time (created_at),
  CONSTRAINT fk_demo_zone FOREIGN KEY (pincode) REFERENCES zones(pincode),
  CONSTRAINT fk_demo_event FOREIGN KEY (event_id) REFERENCES dci_events(id) ON DELETE SET NULL
);

CREATE TABLE telegram_links (
  phone      VARCHAR(16) PRIMARY KEY,
  chat_id    BIGINT NOT NULL UNIQUE,
  created_at DATETIME(3) NOT NULL
);
