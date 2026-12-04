# Implementation roadmap

The local foundation, synthetic data generator, raw ingestion layer, transformation layer, dashboard, and optional orchestration are implemented.

## Phase 0: design and structure

- Define synthetic-only boundaries, input envelope, modelling grain, snapshot selection, quality rules, and failure behaviour.
- Establish component directories and an architecture diagram.
- Done when the contracts are internally consistent and reviewable before ingestion is implemented.

## Phase 1: reproducible local foundation

- Choose compatible pinned Python and PostgreSQL versions; document prerequisites, configuration, and resource expectations. Pin dbt-postgres and the orchestration stack when they are introduced.
- Add a minimal PostgreSQL service, example environment file, schema migrations, and a way to run without Airflow.
- Verify a clean checkout can create its database and run basic checks with no real credentials. Compose startup, connection, migrations, repeat migrations, and database tests passed against an isolated PostgreSQL instance.

## Phase 2: synthetic data generator

- Define source payload formats and deterministic generation configuration.
- Generate fictional bulletins, revisions, quality defects, and separate test metadata.
- Verify reproducibility, IDs, source formats, scenario contents, configuration validation, and safe output handling.

## Phase 3: ingestion

- Implement envelope validation, transactional loading, content hashes, and run metadata.
- Verify duplicate replay, conflicting identities, and rollback on failure.

## Phase 4: transformations and quality

Complete: dbt models, recorded builds, data-quality checks, and PostgreSQL integration tests are in place.

- Implement dbt source declarations, staging validation, quality issue models, snapshot selection, and marts.
- Test valid, invalid, duplicate, revised, and empty bulletins; test time overlaps and room utilization.
- Verify rebuilding from raw produces equivalent outputs and failed tests return a nonzero status.

## Phase 5: dashboard

Complete: the Streamlit dashboard presents synthetic analytics, data quality, and run status.

- Add a Streamlit dashboard with fictional data labels, analytics, quality details, and last-run/freshness status.

## Phase 6: orchestration and portfolio polish

Implemented: a retry-safe standalone workflow, optional Airflow DAG, CI workflow, architecture and lineage diagrams, dashboard screenshot, data dictionary, and technical walkthrough. The DAG and failure/recovery path have been tested locally. The original six-phase scope passed GitHub Actions. Subsequent extensions add real-data synchronization and experimental AI extraction; CI covers deterministic tests, not the live account or GPU inference.

- Add an optional local Airflow profile with a DAG that calls the standalone workflow and safely retries tasks.
- Demonstrate a successful run, an injected failure, and recovery.

- Add CI, architecture and lineage diagrams, representative screenshots, a data dictionary, and a short technical walkthrough.
- Document tradeoffs, privacy boundaries, known limitations, and the distinction between synthetic local workloads and production-scale cloud experience.
- Linking this companion repository from ClassWire is optional; no change to the live application is required.

Avoid benchmarking claims until measurements are reproducible and documented. Do not introduce Kafka, Spark, or a cloud warehouse without a concrete workload or learning goal.

[Back to README](../README.md)

## Extensions and current limits

- Implemented: read-only ClassWire snapshot imports, automatic daily revision synchronization, real-row quarantine, source labels, and dashboard refresh.
- Experimental: local LFM2.5 row extraction with schema constraints, literal-source checks, and manual review. No evaluated accuracy score or automatic AI fallback is claimed.
- Remaining improvements: authoritative teaching dates from ClassWire, richer monitoring and alerts, durable hosted operation, and a representative AI evaluation set.
- Verification includes live snapshot reads, a real-data dbt build, and isolated tests for changed and unchanged snapshots. It does not establish production-scale reliability.
