# Synthetic timetable batches

The generator creates fictional timetable data without connecting to ClassWire or a database.

Each run creates `batch.json` and a separate `manifest.json`. Existing output directories are left untouched; generated data under `data/generated/` is ignored by Git.

`batch.json` follows the [input envelope](../docs/data-model.md#input-envelope). `manifest.json` is test metadata: it records the configuration, counts, scenario-to-bulletin mapping, affected row IDs, and SHA-256 of the exact batch file. Ingestion and validation must not use the manifest as evidence that a row is valid or invalid.

## Configuration

- A seed, date range, generation timestamp, and output directory are required. Timestamps are normalized to UTC.
- Date ranges are inclusive and limited to 366 days; each day can contain 2–50 classes.
- Runs can include all, some, or none of the scenarios below.
- Each generation configuration is its own synthetic dataset namespace. A changed seed, range, timestamp, size, or scenario set changes its source and batch IDs. Repeating the same effective configuration yields byte-identical files; scenario order and equivalent timestamp offsets are normalized.
- Each day has a normal revision 1. Selected scenarios create successive complete replacement snapshots for the first day, in the fixed order below. Each snapshot carries the same source and date and a distinct revision and bulletin ID. `published_at` advances one second per revision from the supplied timestamp; it is fictional and may precede or follow the teaching date.

| Scenario | Generated change |
| --- | --- |
| `revision` | Changes one room and removes the last class from the replacement snapshot |
| `missing_code` | The first row has an empty course code |
| `invalid_time` | The first row ends at its start time |
| `duplicate` | A copy of the first class has a separate row ID but the same class identity |
| `parse_error` | The first row has a malformed source payload |
| `empty` | A valid replacement bulletin has no records |

The manifest records intended defects for tests; actual checks will be implemented in later phases. Because `empty` is last by default, it is the highest eligible revision on the first day under the planned selection contract. Generate a clean-only batch or select scenarios explicitly when that is not desired.

## Source payloads

All envelopes are JSON. Normal rows have eight values in this fixed order: `course_code`, `course_name`, `section_code`, `faculty_id`, `room_id`, `delivery_mode`, `start_time`, `end_time`. Dates are inherited from the bulletin. Fields use fictional IDs and names. All generated times are local campus times in `Asia/Karachi`.

- `json_table`: `payload.cells` is an object with those eight named string fields.
- `html_table`: `payload.html` is one HTML `<tr>` with eight escaped `<td>` cells in that order.
- `plain_text`: `payload.text` is one tab-separated line of eight values in that order. The generator does not put tabs or newlines inside field values.

Normal days cycle through these formats. The default defect scenarios apply to the first day, which is `json_table`; the parse-error fixture uses a string instead of the required `cells` object. No production parser or ingestion code is implemented here.
