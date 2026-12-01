# Architecture and decisions

## Purpose and boundaries

This project uses fictional timetable bulletins to explore analytics engineering around the ClassWire domain. The plan is to load them into PostgreSQL, transform them with dbt, and report on them with Streamlit. It has no access to production Firestore, Gmail, credentials, or user data.

The pipeline is batch-oriented. Each bulletin is a versioned snapshot for one teaching date and source. Kafka and Spark aren't part of the initial scope.

## Components

1. The deterministic Python generator produces fictional JSON files and a separate manifest, including controlled defects and revisions. See [synthetic data](../data/README.md).
2. Python ingestion validates batch and bulletin envelopes, stores raw records unchanged, and records ingestion outcomes in PostgreSQL.
3. dbt staging models normalize source fields and classify individual records as valid or invalid. Invalid records remain traceable and appear in quality outputs.
4. dbt intermediate models select the latest valid bulletin per source and teaching date and resolve its active classes.
5. dbt marts provide schedule, room-use, faculty-overlap, and quality metrics.
6. Streamlit reads reporting models; it does not alter raw data or trigger ingestion.
7. Airflow orchestrates a pre-existing command-line workflow. The same tasks must remain runnable without Airflow.

The local foundation uses Docker Compose for PostgreSQL 17.12 with a localhost-only port, a persistent named volume, and bounded CPU/memory. The Python CLI provides connectivity checks, checksum-protected SQL migrations, offline synthetic data generation, and raw ingestion. dbt transformations, Airflow, and the dashboard remain future additions; their versions and limits will be chosen when implemented. GitHub Actions is planned, not yet configured.

## Target storage layers

| PostgreSQL schema | Purpose | Mutation policy |
| --- | --- | --- |
| `raw` | Immutable source bulletins, raw rows, and ingestion metadata | Append only, except transactional operational status changes |
| `staging` | Normalized fields, validation results, and rejected rows | Rebuilt deterministically from raw inputs |
| `intermediate` | Chosen bulletin versions and current valid class records | Derived and rebuildable |
| `marts` | Aggregations and dashboard-ready tables | Derived and rebuildable |

The four schemas are created by the first migration. The raw ingestion tables are implemented; staging, intermediate, and mart models remain targets. Materialization choices, additional indexes, and physical database roles will be specified in later phases.

## Operating principles

- The same generation configuration must produce the same data and stable identifiers; no secrets or real personal information belong in fixtures.
- A failed load or transform must not present a partial run as successful. Raw data remains available for investigation.
- Rerunning the same input is safe; an altered payload using an existing identifier is a conflict, not a silent overwrite.
- Analytics are explicitly fictional. Reports state their grain and limitations.
- Use bounded local resource settings and small default fixtures; the full Airflow setup is optional during normal development.

[Back to README](../README.md)
