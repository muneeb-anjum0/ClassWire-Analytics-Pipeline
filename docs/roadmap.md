# Implementation roadmap

The Phase 1 local foundation is complete. Later phases remain planned.

## Phase 0: design and structure

- Define synthetic-only boundaries, input envelope, modelling grain, snapshot selection, quality rules, and failure behaviour.
- Establish component directories and an architecture diagram.
- Done when the contracts are internally consistent and reviewable before ingestion is implemented.

## Phase 1: reproducible local foundation

- Choose compatible pinned Python and PostgreSQL versions; document prerequisites, configuration, and resource expectations. Pin dbt-postgres and the orchestration stack when they are introduced.
- Add a minimal PostgreSQL service, example environment file, schema migrations, and a way to run without Airflow.
- Verify a clean checkout can create its database and run basic checks with no real credentials. Compose startup, connection, migrations, repeat migrations, and database tests passed against an isolated PostgreSQL instance.

## Phase 2: generator and ingestion

- Specify each synthetic source payload format and deterministic generation configuration.
- Implement generation, envelope validation, transactional loading, content hashes, and run metadata.
- Verify deterministic output, duplicate replay, conflicting identities, and rollback on failure.

## Phase 3: transformations and quality

- Implement dbt source declarations, staging validation, quality issue models, snapshot selection, and marts.
- Test valid, invalid, duplicate, revised, and empty bulletins; test time overlaps and room utilization.
- Verify rebuilding from raw produces equivalent outputs and failed tests return a nonzero status.

## Phase 4: orchestration and dashboard

- Add an optional local Airflow profile with a DAG that calls the standalone workflow and safely retries tasks.
- Add a Streamlit dashboard with fictional data labels, analytics, quality details, and last-run/freshness status.
- Demonstrate a successful run, an injected failure, and recovery.

## Phase 5: portfolio polish

- Add CI, architecture and lineage diagrams, setup commands, representative screenshots, data dictionary, and a short technical walkthrough.
- Document tradeoffs, privacy boundaries, known limitations, and the distinction between synthetic local workloads and production-scale cloud experience.
- Link this companion repository from ClassWire only when ready; no change to the live application is required.

Avoid benchmarking claims until measurements are reproducible and documented. Do not introduce Kafka, Spark, or a cloud warehouse without a concrete workload or learning goal.

[Back to README](../README.md)
