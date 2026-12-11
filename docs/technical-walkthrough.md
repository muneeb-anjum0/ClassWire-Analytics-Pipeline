# Technical walkthrough

ClassWire Analytics generates fictional timetable bulletins in three formats and loads the raw envelopes and payloads into PostgreSQL. Ingestion validates envelopes, records attempts, and uses content hashes to distinguish safe replays from conflicting identifiers.

The dbt layer parses rows, records quality issues, and selects the highest eligible bulletin revision for each source and date. A broken revision cannot replace a previous valid snapshot. Empty valid snapshots are supported. Reporting models cover class counts, room utilization, faculty conflicts, and quality issues. The dashboard reads only snapshots whose recorded pipeline status is fresh.

The standalone workflow generates a deterministic seven-day batch from a logical date, ingests it, and runs a recorded dbt build. The Airflow DAG runs those stages in order and retries each stage. A retried ingest is safe because the generated batch and its identifiers are unchanged for that logical date. Each date produces an independent synthetic source namespace; it is not a simulated revision of the previous day's source.

The dashboard below shows a local run with fictional records:

![Synthetic timetable analytics dashboard](images/dashboard.png)

A deliberately invalid campus-hours configuration causes a dbt data test to fail and records a failed build. Re-running the workflow with valid configuration builds the models again and restores a fresh status. This failure and recovery path is covered by an integration test.

## Tradeoffs and limits

- Synthetic fixtures coexist with optional real ClassWire imports. Only the configured saved Firestore snapshot is read; Gmail is not accessed.
- The local Airflow profile uses its standalone configuration and is for demonstration, not a production deployment. It is paused on first creation.
- dbt commits models separately. A failed build can leave partial updates; the dashboard checks status and holds a shared advisory lock before reading results.
- Freshness tracks batch counts from the supported ingestion path, not manual raw-table changes. Interrupted processes can leave run records marked `running` and need operational investigation.
- The dashboard caps each model at 5,000 rows and warns when it truncates. It is not designed for large-scale reporting.
- Local execution and CI do not demonstrate production-scale orchestration, cloud warehousing, or benchmarked throughput.

[Back to README](../README.md)

## Real-data extension

A separate polling worker reads the selected ClassWire snapshot every minute. Changed daily records receive new revisions; unchanged snapshots are skipped. Previous raw snapshots remain available. The dashboard defaults to the real source when present and reloads its data every 30 seconds. Bad real rows appear in quality reports while valid rows remain reportable.

Teaching dates are derived from the weekday on or after email receipt, consistent with the initially confirmed dates. Late or advance emails can break that assumption. The dashboard reports source-sync failures, the last successful source sync and the timestamp when ClassWire last checked Gmail. These are separate from warehouse build status. A failed poll preserves the last published data and shows a warning. Missing check-ins for over three minutes also show a warning. A database outage can prevent the worker from recording a failure; the dashboard reports unavailable data or an overdue check-in. The host must remain online.

The [two-minute demo](demo.md) runs on an isolated fictional database. The [repair evaluation](../evaluation/README.md) compares the production model gate against a deterministic selector and includes per-row outputs.
