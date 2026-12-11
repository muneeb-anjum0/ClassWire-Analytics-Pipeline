CREATE TABLE raw.source_sync_status (
 source_id text PRIMARY KEY,
 last_attempt_at timestamptz NOT NULL,
 last_success_at timestamptz,
 source_checked_at timestamptz,
 status text NOT NULL CHECK (status IN ('running','succeeded','failed')),
 error_code text,
 consecutive_failures integer NOT NULL DEFAULT 0
);
