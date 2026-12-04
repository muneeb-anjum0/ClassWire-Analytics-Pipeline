# Pipeline contracts

Generation, ingestion, transformation, quality checks, dashboard reporting, and optional Airflow orchestration are implemented.

## 1. Generate

- Inputs: an explicit seed, generator version, fixed generation timestamp, date range, dataset size, and defect scenario configuration.
- Output: a deterministic JSON batch matching the [input envelope](data-model.md#input-envelope); identical inputs produce byte-identical output, including IDs and timestamps.
- All people, identifiers, courses, and records are fictional. The generator does not connect to Gmail, Firestore, or production systems.
- Scenarios must include normal bulletins, revisions, missing values, invalid time ranges, duplicate rows, parser failures, and an empty schedule. Defects are intentional and identifiable in fixture metadata that is not consumed as a substitute for validation.

## 2. Ingest

- Input: a complete generated batch. Output: committed raw records and a batch outcome, or a failed outcome with an actionable error.
- Validate the envelope, identifiers, schema version, timestamp formats, and duplicate bulletin/row IDs before publishing raw records. Do not reject a whole batch merely because a row payload has invalid class data; staging reports that later.
- Preserve the original payload and lineage. Load transactionally: no partially committed batch may be marked successful.
- Idempotency: use stable batch and bulletin IDs and a canonical content hash. Replaying the same ID and identical content is a no-op; the same ID with different content fails explicitly. A new batch may repeat an identical previously loaded bulletin without duplicating it; conflicting bulletin IDs fail the batch. Two distinct IDs claiming the same `(source_id, teaching_date, revision)` also conflict.
- Store both source `published_at` and ingestion time. Neither is interchangeable with teaching date.

The loader records each database-backed attempt in `raw.ingestion_runs`. Successful attempts include the batch ID and counts of new and reused bulletins and new rows. A replay creates a new successful run but adds no raw data. Invalid envelopes and conflicts are marked failed with an error code; if a batch ID passed validation, it is attached to the run. A process interruption or lost database connection can leave an attempt marked `running`. Unreadable or invalid JSON fails before a database connection and therefore has no run record.

`raw.batches` and `raw.bulletins` retain their original JSON envelopes. `raw.bulletin_rows` stores the original payload objects and row order; `raw.batch_bulletins` connects every batch to its bulletins, including bulletins reused from another batch. The loader validates the row envelope, not the source-shaped content inside the payload. Consequently, intentionally broken course values and malformed source representations are retained for later quality checks.

## 3. Parse, validate, and select

- Normalize raw rows without destroying source values. Each row must be accounted for as valid or rejected and retain its lineage. Distinguish parsing, missing-field, invalid-time, invalid-enum, and duplicate-key issues.
- All row issues are visible. Synthetic bulletins with any issue are ineligible; real ClassWire bulletins publish only rows without issues. An empty valid bulletin is eligible and represents an empty day.
- Select the highest eligible revision independently for each source and teaching date. When none exists, report missing current data rather than treating a broken bulletin as an empty schedule.
- All stages are reproducible from committed raw data. A failed model or test records a failed run. Because dbt commits models separately, a failure can leave partially updated tables; consumers must check `mart_pipeline_status` and must not assume the prior tables remain intact. Direct dbt invocation bypasses this run tracking.

## 4. Transform and test

- Build models in dependency order: raw source checks, staging, intermediate snapshot selection, marts, and quality tests.
- Tests cover unique raw keys, required fields, interval validity, duplicate class keys, referential integrity, snapshot selection, empty days, invalid revisions, and deterministic derived metrics.
- Validate room occupancy using interval unions and faculty conflicts using unique unordered overlapping pairs. Include tests for nested, simultaneous, and adjacent intervals.
- A data test failure must produce a nonzero command status and a visible failed run. Preserve diagnostic results where practical.
- The recorded transformation holds the same advisory lock as ingestion, preventing loader commits during a build. Its status view detects later batches by comparing their count with the count at build time. It cannot detect manual modifications to raw tables.

## 5. Orchestrate and report

- The standalone workflow runs independently of Airflow. The DAG invokes the same stages in order; each logical date produces a deterministic batch so ingestion retries are idempotent.
- Airflow records task attempts; PostgreSQL records separate ingestion and transformation runs. Ingestion records batch ID and loaded counts, and the quality models report rejected rows. There is no single end-to-end run record combining all counts. Do not log source payloads or secrets.
- The dashboard reads reporting models, identifies data as synthetic, shows the last successful run and last attempt, and warns when results are stale or a run failed. It must not present seeded anomalies as real campus facts.
- Document credentials through environment variables and provide only example values in version control. Never commit `.env` files or real account data.

## Acceptance scenarios

1. Load one valid bulletin and build the expected current classes and marts.
2. Replay the same batch and verify row counts do not increase.
3. Submit changed content under an existing ID and verify an explicit conflict with no partial commit.
4. Load a valid higher revision and verify the previous snapshot is superseded, including a class omitted from the new version.
5. Load a broken higher revision and verify its issues are visible while the prior eligible snapshot remains current.
6. Load an empty valid higher revision and verify the current schedule is empty for that date.
7. Verify duplicate keys, missing codes, invalid time ranges, and parsing failures produce traceable issues.
8. Verify overlapping room intervals are unioned, faculty conflicts are unique, and adjacent meetings do not conflict.
9. Simulate a failed task and verify no run is marked successful and the dashboard exposes the last successful state.

[Back to README](../README.md)

Real ClassWire sources use row-level quarantine: the latest nonempty real bulletin can publish only its valid rows. Synthetic sources retain whole-bulletin rejection. Empty snapshots remain valid; rejected rows remain traceable in quality models.
