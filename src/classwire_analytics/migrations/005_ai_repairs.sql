CREATE TABLE raw.ai_repairs (
 input_hash text PRIMARY KEY,
 report jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
