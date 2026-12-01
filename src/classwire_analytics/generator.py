"""Generate reproducible, fictional timetable batches without external data."""

from __future__ import annotations

import argparse
import copy
import hashlib
import html
import json
import random
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

GENERATOR_VERSION = "1.0.0"
FIELDS = ("course_code", "course_name", "section_code", "faculty_id", "room_id",
          "delivery_mode", "start_time", "end_time")
FORMATS = ("json_table", "html_table", "plain_text")
SCENARIOS = ("revision", "missing_code", "invalid_time", "duplicate", "parse_error", "empty")


@dataclass(frozen=True)
class Config:
    seed: int
    start_date: date
    end_date: date
    generated_at: datetime
    rows_per_day: int = 4
    scenarios: tuple[str, ...] = SCENARIOS

    def __post_init__(self) -> None:
        if self.end_date < self.start_date or (self.end_date - self.start_date).days >= 366:
            raise ValueError("Date range must be between 1 and 366 days, inclusive")
        if self.generated_at.utcoffset() is None:
            raise ValueError("generated_at must include a timezone offset")
        if not 2 <= self.rows_per_day <= 50:
            raise ValueError("rows_per_day must be between 2 and 50")
        if len(set(self.scenarios)) != len(self.scenarios) or set(self.scenarios) - set(SCENARIOS):
            raise ValueError("Scenarios must be unique and supported")


def _json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _digest(value: object) -> str:
    return hashlib.sha256(_json_bytes(value)).hexdigest()[:16]


def _encode_payload(row: dict[str, str], source_format: str) -> dict[str, object]:
    if source_format == "json_table":
        return {"cells": dict(row)}
    values = [row[field] for field in FIELDS]
    if source_format == "html_table":
        return {"html": "<tr>" + "".join(f"<td>{html.escape(value)}</td>" for value in values) + "</tr>"}
    return {"text": "\t".join(values)}


def generate(config: Config) -> tuple[dict, dict]:
    """Return a batch and a separate test manifest; no database or network access."""
    timestamp = config.generated_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    ordered_scenarios = tuple(name for name in SCENARIOS if name in config.scenarios)
    settings = {"seed": config.seed, "start_date": config.start_date.isoformat(),
                "end_date": config.end_date.isoformat(), "generated_at": timestamp,
                "rows_per_day": config.rows_per_day, "scenarios": ordered_scenarios,
                "generator_version": GENERATOR_VERSION}
    dataset_id = _digest(settings)
    source_id = f"synthetic-campus-{dataset_id}"
    batch_id = f"batch-{dataset_id}"
    bulletins: list[dict] = []
    expectations: list[dict] = []

    def bulletin(day: date, revision: int, fmt: str, rows: list[dict], scenario: str) -> None:
        bulletin_id = f"bulletin-{_digest([source_id, day.isoformat(), revision])}"
        published_at = (config.generated_at.astimezone(timezone.utc) + timedelta(seconds=revision - 1))
        records = [{"row_id": f"row-{index + 1:04d}", "payload": _encode_payload(row, fmt)}
                   for index, row in enumerate(rows)]
        if scenario == "parse_error":
            records[0]["payload"] = {"cells": "not-an-object"} if fmt == "json_table" else (
                {"html": "<tr><td>incomplete"} if fmt == "html_table" else {"text": "incomplete"})
        bulletins.append({"bulletin_id": bulletin_id, "source_id": source_id,
                          "teaching_date": day.isoformat(), "revision": revision,
                          "published_at": published_at.isoformat().replace("+00:00", "Z"),
                          "source_format": fmt, "records": records})
        expectations.append({"bulletin_id": bulletin_id, "scenario": scenario,
                             "affected_row_ids": (["row-0001", f"row-{len(records):04d}"]
                                                  if scenario == "duplicate" else
                                                  ["row-0001"] if scenario in {"missing_code", "invalid_time", "parse_error"} else [])})

    first_rows: list[dict[str, str]] = []
    first_format = FORMATS[0]
    for offset in range((config.end_date - config.start_date).days + 1):
        day = config.start_date + timedelta(days=offset)
        rng = random.Random(f"{config.seed}:{day.isoformat()}:{GENERATOR_VERSION}")
        rows = []
        for index in range(config.rows_per_day):
            # Distinct sections/courses make deliberate duplicates unambiguous.
            slot = index % 8
            start = 8 * 60 + slot * 90
            end = start + 60
            rows.append({"course_code": f"SYN {index + 101:03d}",
                         "course_name": f"Fictional Course {index + 1:02d}",
                         "section_code": f"SYN-{index + 1:02d}A",
                         "faculty_id": f"FAC-{rng.randrange(1, 9):03d}",
                         "room_id": f"ROOM-{rng.randrange(1, 7):03d}",
                         "delivery_mode": "in_person",
                         "start_time": f"{start // 60:02d}:{start % 60:02d}",
                         "end_time": f"{end // 60:02d}:{end % 60:02d}"})
        fmt = FORMATS[offset % len(FORMATS)]
        bulletin(day, 1, fmt, rows, "normal")
        if offset == 0:
            first_rows, first_format = rows, fmt

    revision = 1
    for scenario in ordered_scenarios:
        revision += 1
        rows = copy.deepcopy(first_rows)
        if scenario == "revision":
            rows[0]["room_id"] = "ROOM-999"
            rows.pop()  # A complete replacement can omit an old class.
        elif scenario == "missing_code":
            rows[0]["course_code"] = ""
        elif scenario == "invalid_time":
            rows[0]["end_time"] = rows[0]["start_time"]
        elif scenario == "duplicate":
            rows.append(copy.deepcopy(rows[0]))
        elif scenario == "empty":
            rows = []
        bulletin(config.start_date, revision, first_format, rows, scenario)

    batch = {"schema_version": "1.0", "batch_id": batch_id, "generator_version": GENERATOR_VERSION,
             "seed": config.seed, "generated_at": timestamp, "bulletins": bulletins}
    manifest = {"batch_id": batch_id, "synthetic": True, "configuration": settings,
                "bulletin_count": len(bulletins), "row_count": sum(len(b["records"]) for b in bulletins),
                "expected_scenarios": expectations, "batch_sha256": hashlib.sha256(_json_bytes(batch)).hexdigest()}
    return batch, manifest


def _timestamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.utcoffset() is None:
            raise ValueError("timezone required")
        return parsed
    except ValueError as error:
        raise argparse.ArgumentTypeError("Use an ISO timestamp with timezone, e.g. 2026-01-01T00:00:00Z") from error


def _date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Use an ISO date, e.g. 2026-01-01") from error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--start-date", required=True, type=_date)
    parser.add_argument("--end-date", required=True, type=_date)
    parser.add_argument("--generated-at", required=True, type=_timestamp)
    parser.add_argument("--rows-per-day", type=int, default=4)
    parser.add_argument("--scenarios", nargs="*", choices=SCENARIOS, default=list(SCENARIOS),
                        help="Scenarios to include; pass the flag alone for normal bulletins only")
    parser.add_argument("--output", required=True, type=Path, help="New output directory; must not already exist")
    args = parser.parse_args(argv)
    try:
        config = Config(args.seed, args.start_date, args.end_date, args.generated_at,
                        args.rows_per_day, tuple(args.scenarios))
        batch, manifest = generate(config)
        # Create an exclusive directory so neither file can overwrite user data.
        args.output.mkdir(parents=True, exist_ok=False)
        (args.output / "batch.json").write_bytes(_json_bytes(batch))
        (args.output / "manifest.json").write_bytes(_json_bytes(manifest))
    except (ValueError, OSError, OverflowError) as error:
        print(f"Generation failed: {error}", file=sys.stderr)
        return 1
    print(f"Generated {len(batch['bulletins'])} fictional bulletins in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
