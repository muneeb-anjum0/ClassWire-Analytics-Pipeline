CREATE TABLE raw.ingestion_runs (
    run_id uuid PRIMARY KEY,
    batch_id text,
    status text NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    new_bulletins integer NOT NULL DEFAULT 0,
    reused_bulletins integer NOT NULL DEFAULT 0,
    new_rows integer NOT NULL DEFAULT 0,
    error_code text
);

CREATE TABLE raw.batches (
    batch_id text PRIMARY KEY,
    content_hash text NOT NULL,
    schema_version text NOT NULL,
    generator_version text NOT NULL,
    generated_at timestamptz NOT NULL,
    source_envelope jsonb NOT NULL,
    first_ingested_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE raw.bulletins (
    bulletin_id text PRIMARY KEY,
    source_id text NOT NULL,
    teaching_date date NOT NULL,
    revision integer NOT NULL CHECK (revision > 0),
    published_at timestamptz NOT NULL,
    source_format text NOT NULL CHECK (source_format IN ('json_table', 'html_table', 'plain_text')),
    content_hash text NOT NULL,
    source_envelope jsonb NOT NULL,
    first_ingested_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source_id, teaching_date, revision)
);

CREATE TABLE raw.batch_bulletins (
    batch_id text NOT NULL REFERENCES raw.batches (batch_id),
    bulletin_id text NOT NULL REFERENCES raw.bulletins (bulletin_id),
    position integer NOT NULL CHECK (position >= 0),
    PRIMARY KEY (batch_id, bulletin_id),
    UNIQUE (batch_id, position)
);

CREATE TABLE raw.bulletin_rows (
    bulletin_id text NOT NULL REFERENCES raw.bulletins (bulletin_id),
    row_id text NOT NULL,
    position integer NOT NULL CHECK (position >= 0),
    payload jsonb NOT NULL,
    PRIMARY KEY (bulletin_id, row_id),
    UNIQUE (bulletin_id, position)
);
