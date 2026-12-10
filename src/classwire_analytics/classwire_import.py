"""Import an explicitly selected ClassWire weekly source snapshot."""
from __future__ import annotations
import argparse
from datetime import date, datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re

from .ingestion import validate_batch


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:24]


def convert(snapshot: dict, dates: dict[str, str], source: str, revision: int, published_at: str) -> dict:
    if snapshot.get("snapshot_version") != 1 or not isinstance(snapshot.get("items"), list):
        raise ValueError("A complete ClassWire weekly source snapshot is required")
    if not re.fullmatch(r"[a-z0-9-]{1,64}", source):
        raise ValueError("Source must be a stable, non-personal campus identifier")
    published = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
    if published.utcoffset() is None:
        raise ValueError("Published timestamp requires a timezone")
    published_at = published.astimezone(timezone.utc).isoformat()
    if not dates:
        raise ValueError("Explicit teaching dates are required")
    grouped = {}
    for day, value in dates.items():
        parsed = date.fromisoformat(value)
        if parsed.strftime("%A") != day:
            raise ValueError("Teaching date does not match weekday")
        grouped[day] = []
    # Repair a missing code only when this snapshot has one unambiguous
    # code for the exact same normalized course title and section.
    def identity(item):
        return tuple(" ".join((value or "").casefold().split()) for value in
                     (item.get("course_title"), item.get("semester_display") or item.get("section")))
    known = {}
    for item in snapshot["items"]:
        key, code = identity(item), (item.get("course_code") or "").strip()
        if all(key) and code:
            known.setdefault(key, set()).add(code)
    for item in snapshot["items"]:
        day = item.get("schedule_day")
        if day not in grouped:
            raise ValueError("Every source weekday must have an explicit teaching date")
        match = re.fullmatch(r"\s*(\d{1,2}:\d{2}\s*[AP]M)\s*[-–]\s*(\d{1,2}:\d{2}\s*[AP]M)\s*", item.get("time", ""), re.I)
        start = end = ""
        if match:
            try:
                start, end = [datetime.strptime(re.sub(r'\s+', '', t).upper(), "%I:%M%p").strftime("%H:%M") for t in match.groups()]
            except ValueError:
                start = end = ""
        faculty = (item.get("faculty_name") or item.get("faculty") or "").strip()
        room = (item.get("room") or "").strip()
        candidates = known.get(identity(item), set())
        code = (item.get("course_code") or "").strip()
        if not code and len(candidates) == 1:
            code = next(iter(candidates))
        cells = {"course_code": code,
                 "course_name": (item.get("course_title") or "").strip(),
                 "section_code": (item.get("semester_display") or item.get("section") or "").strip(),
                 "faculty_id": faculty,
                 "room_id": room,
                 "delivery_mode": "online" if "online" in room.casefold() else "in_person",
                 "start_time": start, "end_time": end}
        # Unknown fields, account IDs, mail IDs, queries and raw email text are never copied.
        grouped[day].append({"cells": cells,
            "source_fields": {"course": str(item.get("course") or ""), "course_title": str(item.get("course_title") or ""), "faculty": faculty, "room": room, "section": cells["section_code"]},
            "provenance": {"origin": "classwire", "campus": item.get("campus", "")}})
    bulletins = []
    for day, rows in sorted(grouped.items()):
        # Empty days need explicit source evidence, rather than absence in a filtered result.
        if not rows and day not in snapshot.get("message_ids_by_day", {}):
            raise ValueError("Empty day has no source bulletin evidence")
        rows.sort(key=digest)
        body = {"source_id": "real-classwire-" + source, "teaching_date": dates[day], "revision": revision,
                "published_at": published_at, "source_format": "json_table",
                "records": [{"row_id": f"row-{i}", "payload": row} for i, row in enumerate(rows)]}
        bulletins.append({"bulletin_id": "classwire-" + digest(body), **body})
    batch = {"schema_version": "1.0", "generator_version": "classwire-import-v1", "seed": 0,
             "generated_at": published_at, "bulletins": bulletins}
    batch["batch_id"] = "classwire-" + digest(batch)
    validate_batch(batch)
    return batch


def read_firestore(project: str, document_id: str) -> dict:
    from google.cloud import firestore
    doc = firestore.Client(project=project).collection("timetable_source_cache").document(document_id).get()
    if not doc.exists:
        raise ValueError("Weekly source document not found")
    payload = doc.to_dict()
    if payload.get("source_gzip"):
        return json.loads(gzip.decompress(payload["source_gzip"]))
    return payload["source_data"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--snapshot", type=Path)
    inputs.add_argument("--firestore-document")
    parser.add_argument("--project")
    parser.add_argument("--dates", required=True, type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--revision", required=True, type=int)
    parser.add_argument("--published-at", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists")
    try:
        snapshot = json.loads(args.snapshot.read_text()) if args.snapshot else read_firestore(args.project, args.firestore_document)
        batch = convert(snapshot, json.loads(args.dates.read_text()), args.source, args.revision, args.published_at)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(batch, stream, indent=2)
        print("Import candidate saved. Load with the existing ingestion command, then run the recorded transformation.")
        return 0
    except Exception as error:
        print(f"Import failed: {type(error).__name__}. No snapshot was ingested.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
