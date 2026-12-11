# Reporting data dictionary

Records may describe synthetic campuses or an explicitly selected real ClassWire source. Current real imports retain faculty names and room labels, with campus-qualified room grouping. Earlier revisions can contain pseudonymous identifiers. Dates and times are local to Asia/Karachi; ingestion and run timestamps include time zones.

| Model | Grain | Main fields |
| --- | --- | --- |
| `fct_class_occurrences` | One class from the current eligible bulletin | Source and bulletin IDs, teaching date, course, section, faculty, room, delivery mode, start and end |
| `mart_classes_by_course_day` | Source, teaching date, normalized course code | Original course code and occurrence count |
| `mart_room_utilization` | Source, date and in-person room | Class count, occupied and available minutes, utilization percentage, overlap pair count |
| `mart_faculty_conflicts` | Unique pair of overlapping classes for a source, date and faculty member | Both bulletin/row keys and overlap minutes |
| `mart_quality_issues` | Batch, bulletin, row (if applicable), and issue | Format, issue code, explanation, source and date |
| `mart_quality_summary` | Batch, format and issue code | Issue count, distinct affected row count, bulletin-level issue count |
| `mart_pipeline_status` | One status row | Latest build and ingestion status, latest successful build, batch counts and freshness |

Room occupancy is the union of time intervals clipped to the configured campus window. Faculty conflicts are within a source; adjacent classes do not overlap. Quality issues describe all revisions, including rejected revisions. A reused bulletin has an issue for each linked batch.

[Back to README](../README.md)

## Source-sync status

raw.source_sync_status stores one row per configured source, including last_attempt_at, last_success_at, source_checked_at, status, error_code and consecutive_failures. Status is running, succeeded or failed. Source-check time comes from ClassWire and can be older than a successful analytics sync. Error details are not stored.
