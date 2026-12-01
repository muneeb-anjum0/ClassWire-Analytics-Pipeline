# Implementation roadmap

The local foundation, synthetic data generator, raw ingestion layer, transformation layer, and dashboard are complete. Orchestration and portfolio polish remain planned.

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

- Add an optional local Airflow profile with a DAG that calls the standalone workflow and safely retries tasks.
- Demonstrate a successful run, an injected failure, and recovery.

- Add CI, architecture and lineage diagrams, representative screenshots, a data dictionary, and a short technical walkthrough.
- Document tradeoffs, privacy boundaries, known limitations, and the distinction between synthetic local workloads and production-scale cloud experience.
- Link this companion repository from ClassWire only when ready; no change to the live application is required.

Avoid benchmarking claims until measurements are reproducible and documented. Do not introduce Kafka, Spark, or a cloud warehouse without a concrete workload or learning goal.

[Back to README](../README.md)
