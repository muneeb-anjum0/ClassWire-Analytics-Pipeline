# Data model and analytical definitions

This document describes the input and analytics model. Raw, staging, intermediate, and reporting layers are implemented for synthetic data.

## Domain and grain

A **bulletin** is a complete snapshot for one `source_id` and one `teaching_date`. A source represents a synthetic publisher or a selected real ClassWire timetable. A bulletin revision replaces the full earlier snapshot for that source and teaching date; it is not an incremental patch. A class omitted from the latest valid bulletin is therefore no longer current for that source and date.

A **class occurrence** is one scheduled meeting on one date, for one section and course, in one room, with one faculty member. One source bulletin can contain many class occurrences. The initial model intentionally represents one section, one room, and one faculty member per occurrence; shared classes require an explicit later model change.

All teaching dates and local times use `Asia/Karachi`. A class must start and end on the same teaching date, and its end must be strictly after its start. Cross-midnight meetings are outside the initial contract and are rejected with a reason.

## Input envelope

Each generated JSON batch contains these fields:

| Field | Type | Contract |
| --- | --- | --- |
| `schema_version` | string | Exactly `1.0` for this contract |
| `batch_id` | string | Stable, nonempty identifier for one generated batch |
| `generator_version` | string | Version of the synthetic generator |
| `seed` | integer | Seed used for deterministic generation |
| `generated_at` | timestamp | ISO 8601 with timezone; deterministic for a fixed generation configuration |
| `bulletins` | array | Zero or more bulletin envelopes |

Each bulletin has `bulletin_id` (stable string), `source_id` (stable string), `teaching_date` (ISO date), `revision` (positive integer), `published_at` (ISO timestamp with timezone), `source_format` (one of `json_table`, `html_table`, `plain_text`), and `records` (ordered array). Each record has a stable `row_id` unique within its bulletin and a `payload` object. The payload carries source-shaped values; it may be intentionally malformed. The envelope format is JSON for all source formats: `source_format` identifies the representation simulated in the payload, not a promise to scrape real emails.

The generator's [format-specific payload schemas](../data/README.md#source-payloads) define the synthetic rows. All formats must ultimately yield the canonical fields below or an explicit rejection. Synthetic fixtures include malformed payloads; parser outcomes must be produced by actual parsing/validation rules, not invented dashboard counts.

## Canonical class fields

| Field | Type | Rule |
| --- | --- | --- |
| `source_id`, `bulletin_id`, `row_id` | string | Required lineage back to raw data |
| `teaching_date` | date | Inherited from bulletin; required |
| `course_code` | string | Required after trimming and normalization |
| `course_name` | string | Required, nonblank |
| `section_code` | string | Required, nonblank; preserve original and normalized values |
| `faculty_id` | string | Required stable identifier |
| `room_id` | string | Required stable identifier; an online location uses a distinct mode |
| `delivery_mode` | string | `in_person` or `online` |
| `start_time`, `end_time` | local time | Required; end later than start on the same date |

Initial class identity within a bulletin is `(teaching_date, normalized section_code, normalized course_code, start_time, end_time)`. Matching this key twice in a single bulletin is a duplicate even when other attributes disagree; the quality layer must flag all colliding rows rather than choose one silently. Cross-bulletin occurrences are versions of snapshots, not automatic duplicates. The actual raw key is `(bulletin_id, row_id)`.

## Snapshot selection and quality

The selected snapshot is the eligible bulletin with the highest revision for `(source_id, teaching_date)`. Ties are invalid because `(source_id, teaching_date, revision)` is unique; `published_at` is not a tie-breaker. For synthetic sources, eligibility requires every row to pass validation. For real ClassWire sources, a nonempty bulletin is eligible and only valid rows are published; malformed rows are quarantined individually. Empty bulletins are eligible. An empty records array is valid and means no classes that day. An invalid synthetic revision cannot replace an earlier eligible snapshot. A real revision replaces the current snapshot with its valid subset, which can be empty if every row fails. An invalid envelope fails ingestion before the batch's raw records are committed. When no eligible snapshot exists, there is no current schedule for that source and date, and a quality issue is reported.

The staging layer exposes valid parsed rows and rejected rows for all bulletins, including ineligible ones. The intermediate current schedule comes only from selected eligible bulletins. Each quality issue includes `batch_id`, `bulletin_id` and, for row-level issues, `row_id`; it also has a stable issue code and a non-sensitive explanation. One row may have multiple issues.

## Marts

| Model | Grain and definition |
| --- | --- |
| `fct_class_occurrences` | One valid class occurrence in the selected bulletin per source and teaching date. Include source and bulletin lineage. |
| `mart_classes_by_course_day` | One row per source, teaching date, and course code; count class occurrences. |
| `mart_room_utilization` | One row per source, teaching date, and in-person room. Divide the union of scheduled occupied minutes within the configured campus-hours window by the window length; cap at 100%. Report overlaps separately so overlapping classes are not double counted. Online meetings are excluded. |
| `mart_faculty_conflicts` | One row per unique unordered pair of current class occurrences for the same source, faculty, and date whose intervals overlap strictly. Adjacent classes are not conflicts. Include overlap minutes. |
| `mart_quality_issues` | One row per issue, retaining source format, batch, bulletin and optional row lineage. |
| `mart_quality_summary` | One row per batch, source format, and issue code; count issues and distinct affected rows. Bulletin-level issues have no row and are counted separately. |
| `mart_pipeline_status` | One status row with the latest transformation and ingestion attempts, last successful transformation, and freshness based on committed batch count. |

Campus hours must be a documented configuration with a sensible default of 08:00–21:30 local time. Occupancy is clipped to that window; classes outside it remain in the fact table. Multiple `source_id` values are separate reporting scopes: no implicit deduplication or conflict detection across sources.

The room overlap count covers the full scheduled intervals, including portions outside campus hours. Quality issues retain each batch association when a bulletin is reused. The status view detects new batches loaded through ingestion; direct changes to raw tables are outside its freshness contract.

[Back to README](../README.md)

Real ClassWire sources use row-level quarantine: the latest nonempty real bulletin can publish only its valid rows. Synthetic sources retain whole-bulletin rejection. Empty snapshots remain valid; rejected rows remain traceable in quality models.
