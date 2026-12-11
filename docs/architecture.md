# Architecture and decisions

## Purpose and boundaries

This project supports reproducible fictional bulletins and selected real ClassWire timetable snapshots. It loads them into PostgreSQL, transforms them with dbt, and reports the results with Streamlit. The optional real-data worker has read access to one configured ClassWire Firestore snapshot using locally mounted credentials. It does not read Gmail, tokens, account documents, or search history.

The pipeline is batch-oriented. Each bulletin is a versioned snapshot for one teaching date and source. Kafka and Spark aren't part of the initial scope.

## Data flow

```mermaid
flowchart LR
    G[Synthetic generator] --> I[Ingestion] --> P[(PostgreSQL raw)]
    P --> D[dbt validation and models] --> M[(Reporting marts)] --> S[Streamlit]
    A[Airflow optional] --> G
    A --> I
    A --> D
```

See [model lineage](lineage.md) for individual tables.

## Components

1. The deterministic Python generator produces fictional JSON files and a separate manifest, including controlled defects and revisions. See [synthetic data](../data/README.md).
2. Python ingestion validates batch and bulletin envelopes, stores raw records unchanged, and records ingestion outcomes in PostgreSQL.
3. dbt staging models normalize source fields and classify individual records as valid or invalid. Invalid records remain traceable and appear in quality outputs.
4. dbt intermediate models select the latest valid bulletin per source and teaching date and resolve its active classes.
5. dbt marts provide schedule, room-use, faculty-overlap, and quality metrics.
6. Streamlit reads reporting models. Its refresh button asks the sync worker to check the saved ClassWire snapshot and import changed days.
7. An optional Airflow DAG orchestrates migrations, synthetic ingestion, and the recorded dbt build. The same workflow runs independently of Airflow.

The local foundation uses Docker Compose for PostgreSQL 17.12, the dashboard, and optional Airflow, with localhost-only ports, persistent database storage, and bounded CPU/memory. The Python CLI provides connectivity checks, checksum-protected SQL migrations, offline synthetic data generation, raw ingestion, and recorded dbt builds. The Airflow container uses a separate virtual environment for pipeline dependencies. GitHub Actions runs the test suite against PostgreSQL.

## Target storage layers

| PostgreSQL schema | Purpose | Mutation policy |
| --- | --- | --- |
| `raw` | Immutable source bulletins, raw rows, and ingestion metadata | Append only, except transactional operational status changes |
| `staging` | Normalized fields, validation results, and rejected rows | Rebuilt deterministically from raw inputs |
| `intermediate` | Chosen bulletin versions and current valid class records | Derived and rebuildable |
| `marts` | Aggregations and dashboard-ready tables | Derived and rebuildable |

The four schemas are created by the first migration. dbt materializes the staging, intermediate, and reporting models as tables, with a status view for consumers. A transformation holds the ingestion advisory lock while building, so the input cannot change through the loader during a run.

## Operating principles

- The same generation configuration must produce the same data and stable identifiers; no secrets or real personal information belong in fixtures.
- A failed load or transform must not present a partial run as successful. Raw data remains available for investigation.
- dbt commits models individually, so a failed build can leave partially updated tables. Consumers must check `marts.mart_pipeline_status` before trusting the results. Direct dbt invocation bypasses the recorded-run guard.
- The dashboard reads fresh results under a shared advisory lock and a consistent database snapshot. It stops when the pipeline is busy, stale, or failed. Views are limited to 5,000 rows per table and indicate truncation.
- Rerunning the same input is safe; an altered payload using an existing identifier is a conflict, not a silent overwrite.
- Reports distinguish synthetic and real sources. Reports state their grain and limitations.
- Use bounded local resource settings and small default fixtures; the full Airflow setup is optional during normal development.

[Back to README](../README.md)

The dashboard uses a white theme, system fonts, and teal accents. Filters sit above the searchable reporting views.

An optional ClassWire sync service reads one authorized saved Firestore snapshot every minute, appends changed daily revisions, and rebuilds analytics. It never writes back to ClassWire or fetches Gmail. Real-source rows are validated individually; rejected rows remain visible in quality reports. The dashboard polls its snapshot every 30 seconds. Credentials are mounted read-only from an untracked local configuration.

## Import validation and assisted repair

```mermaid
flowchart LR
    A[Saved ClassWire snapshot] --> B[Deterministic normalization]
    B --> C{Row checks}
    C -->|Valid| F[Immutable daily revision]
    C -->|Invalid with source evidence| D[Local model selects candidate]
    C -->|Missing evidence| Q[Unresolved row]
    D --> E[Field evidence and validation gate]
    E --> F
    Q --> F
    F --> G[dbt validation and quarantine]
    G --> H[Published analytics]
```

The sync advisory lock serializes refreshes. The original input and repaired rows travel together in the bulletin. Source equality skips inference and ingestion. Decision caching uses a versioned policy and input hash. Model failures preserve source values and permit retries. Model decisions and unresolved quality findings remain inspectable. The existing transformation lock and recorded build status prevent the dashboard from reading a partial build.

## Source-sync observability

The worker records each attempt in raw.source_sync_status before reading Firestore. Success records the completion time and the source snapshot’s Gmail-check time. Failure records only the exception type and increments the consecutive-failure count; a later success clears the error. The dashboard displays these records independently of the warehouse build guard. An overdue heartbeat warns after three minutes. A successful warehouse build therefore does not imply that the source is current. Synthetic-only runs have no source-sync record.
