-- Unexpected errors, one row for each kind, place and hour, so a crash loop can't fill the disk.
-- Only the type of an error is kept: its message could hold somebody's details.
CREATE TABLE error_log (
  hour    DATETIME NOT NULL,
  source  ENUM('api','job','schedule','worker') NOT NULL,
  place   VARCHAR(100) NOT NULL,
  error   VARCHAR(80) NOT NULL,
  times   INT UNSIGNED NOT NULL DEFAULT 1,
  last_at DATETIME(3) NOT NULL,
  PRIMARY KEY (hour, source, place, error),
  KEY ix_error_last (last_at)
);
