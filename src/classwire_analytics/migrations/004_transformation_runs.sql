CREATE TABLE raw.transformation_runs (
    run_id uuid PRIMARY KEY,
    status text NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    input_batch_count bigint NOT NULL CHECK (input_batch_count >= 0),
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    error_code text
);
