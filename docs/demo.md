# Two-minute pipeline walkthrough

Start the synthetic stack using the [README](../README.md#run-the-synthetic-demo). These steps take about two minutes once the image is built. All data is fictional. A [captured run](../demo/transcript.txt) is available without starting Docker.

## 0:00 · Follow one input

The pipeline log starts with `1. SYNTHETIC INPUT`, showing one generated row. `3. RAW POSTGRESQL RECORD` prints that exact record after ingestion, selected by its bulletin and row IDs. Both should match.

```bash
docker compose -f compose.demo.yaml logs pipeline
```

The generator uses seed 42 and the fixed logical week beginning 7 December 2026. It produces valid records, malformed inputs and several daily revisions.

## 0:25 · Trace the transformation

[stg_timetable_rows.sql](../dbt/models/staging/stg_timetable_rows.sql) parses fields and types times. [stg_row_issues.sql](../dbt/models/staging/stg_row_issues.sql) classifies defects. [int_current_classes.sql](../dbt/models/intermediate/int_current_classes.sql) excludes unresolved rows from the selected daily bulletin. Reporting marts calculate meetings, occupancy and faculty overlaps.

Inspect the normalized version of the first input record (the first linked bulletin and row in this isolated fixture):

```bash
docker compose -f compose.demo.yaml exec postgres psql -U classwire -d classwire_demo -c "SELECT course_code, course_name, start_time, end_time FROM staging.stg_timetable_rows WHERE bulletin_id=(SELECT bulletin_id FROM raw.batch_bulletins ORDER BY position LIMIT 1) AND row_id='row-0001'"
```

Then inspect the published meetings:

```bash
docker compose -f compose.demo.yaml exec postgres psql -U classwire -d classwire_demo -c "SELECT teaching_date, course_code, course_name, start_time, end_time FROM marts.fct_class_occurrences ORDER BY teaching_date, start_time LIMIT 3"
```

## 0:50 · Inspect a quality issue

```bash
docker compose -f compose.demo.yaml exec postgres psql -U classwire -d classwire_demo -c "SELECT issue_code, explanation FROM marts.mart_quality_issues ORDER BY issue_code"
```

The fixture produces five findings across missing codes, invalid times, duplicates and parse failures. Some malformed revisions are rejected as complete synthetic bulletins; the prior eligible revision remains current. The quality mart preserves those historical findings. The dashboard quality view focuses on the newest bulletin, so its count can differ from this historical query.

## 1:10 · Open the dashboard

Visit **[localhost:8502](http://localhost:8502)**. The demo publishes 27 meetings. Search the Schedule view, inspect Courses and Rooms, then open Data quality. The ClassWire refresh button is disabled because this stack uses only fixtures.

![Synthetic dashboard](images/demo-overview.png)

## 1:35 · Verify replay and revisions

The pipeline finishes with `7. REPLAY`. It reports `replayed: true`, `new_rows: 0` and `new_bulletins: 0`. `8. REVISIONS` shows the stored daily revision history, including multiple versions of Monday.

Rerun the walkthrough without duplicating the input:

```bash
docker compose -f compose.demo.yaml run --rm pipeline
```

The first ingestion is now a replay too. The dbt build still runs its checks and republishes derived tables. Stop with `docker compose -f compose.demo.yaml down`; add `--volumes` for a clean demo reset.
