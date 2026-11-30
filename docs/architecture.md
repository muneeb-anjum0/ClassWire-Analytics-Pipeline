# Architecture and decisions

## Purpose and boundaries

This repository is a separate portfolio project inspired by ClassWire's timetable domain. It will generate fictional source bulletins, load them into PostgreSQL, transform them with dbt, and report results through Streamlit. It does not read production Firestore, Gmail, ClassWire credentials, or user data. PostgreSQL is a local relational analytics database here, not a claim of experience running a cloud data warehouse at scale.

The pipeline is batch-oriented: each input bulletin is a versioned snapshot for one teaching date and one source. It is not a streaming system. Kafka and Spark are deliberately outside the initial design.

## Planned components

1. A deterministic Python generator produces fictional JSON files and a manifest, including controlled defects and revisions.
2. Python ingestion validates batch and bulletin envelopes, stores accepted raw records unchanged, and records ingestion outcomes in PostgreSQL.
3. dbt staging models normalize source fields and classify individual records as valid or invalid. Invalid records remain traceable and appear in quality outputs.
4. dbt intermediate models select the latest valid bulletin per source and teaching date and resolve its active classes.
5. dbt marts provide schedule, room-use, faculty-overlap, and quality metrics.
6. Streamlit reads reporting models; it does not alter raw data or trigger ingestion.
7. Airflow orchestrates a pre-existing command-line workflow. The same tasks must remain runnable without Airflow.

The local foundation uses Docker Compose for PostgreSQL 17.12 with a localhost-only port, a persistent named volume, and bounded CPU/memory. The Python CLI provides connectivity checks and checksum-protected SQL migrations. Airflow and the dashboard remain separate future additions; their versions and limits will be chosen when implemented. GitHub Actions is planned, not yet configured.

## Target storage layers

| PostgreSQL schema | Purpose | Mutation policy |
| --- | --- | --- |
| `raw` | Immutable source bulletins, raw rows, and ingestion metadata | Append only, except transactional operational status changes |
| `staging` | Normalized fields, validation results, and rejected rows | Rebuilt deterministically from raw inputs |
| `intermediate` | Chosen bulletin versions and current valid class records | Derived and rebuildable |
| `marts` | Aggregations and dashboard-ready tables | Derived and rebuildable |

The four schemas are created by the first migration. Apart from migration metadata in `raw.schema_migrations`, data models are logical targets. Materialization choices, indexes, and physical database roles will be specified in later phases.

## Operating principles

- The same seed and generator version must produce the same data and stable identifiers; no secret or real personal information belongs in fixtures.
- A failed load or transform must not present a partial run as successful. Raw data remains available for investigation.
- Rerunning the same input is safe; an altered payload using an existing identifier is a conflict, not a silent overwrite.
- Analytics are explicitly fictional. Reports state their grain and limitations.
- Use bounded local resource settings and small default fixtures; the full Airflow setup is optional during normal development.

[Back to README](../README.md)
