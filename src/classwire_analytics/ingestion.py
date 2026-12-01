"""Load a synthetic timetable batch into the immutable raw database layer."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from .db import connection_options

SUPPORTED_FORMATS = {"json_table", "html_table", "plain_text"}
DATE_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
TIMESTAMP_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})\Z")


class BatchError(ValueError):
    """An input cannot be ingested without violating the raw-data contract."""

    def __init__(self, message: str, code: str = "invalid_envelope") -> None:
        super().__init__(message)
        self.code = code


def content_hash(value: object) -> str:
    """Hash JSON values independent of whitespace and object key ordering."""
    try:
        encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                             allow_nan=False).encode("utf-8")
    except (ValueError, TypeError, UnicodeEncodeError) as error:
        raise BatchError("Input contains an unsupported JSON value") from error
    return hashlib.sha256(encoded).hexdigest()


def _object(value: object, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise BatchError(f"{where} must be an object")
    return value


def _text(value: object, where: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip() or "\x00" in value:
        raise BatchError(f"{where} must be a nonempty string without surrounding whitespace")
    return value


def _timestamp(value: object, where: str) -> str:
    value = _text(value, where)
    if not TIMESTAMP_PATTERN.fullmatch(value):
        raise BatchError(f"{where} must be an ISO timestamp with a timezone")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise BatchError(f"{where} must be a valid timestamp") from error
    if parsed.utcoffset() is None:
        raise BatchError(f"{where} must include a timezone")
    return value


def validate_batch(value: object) -> dict[str, Any]:
    """Validate envelopes only; malformed source-shaped row payloads remain raw."""
    batch = _object(value, "batch")
    if batch.get("schema_version") != "1.0":
        raise BatchError("Unsupported schema_version; expected 1.0")
    _text(batch.get("batch_id"), "batch_id")
    _text(batch.get("generator_version"), "generator_version")
    if type(batch.get("seed")) is not int:
        raise BatchError("seed must be an integer")
    _timestamp(batch.get("generated_at"), "generated_at")
    if not isinstance(batch.get("bulletins"), list):
        raise BatchError("bulletins must be an array")
    bulletin_ids: set[str] = set()
    revisions: set[tuple[str, str, int]] = set()
    for index, value in enumerate(batch["bulletins"]):
        bulletin = _object(value, f"bulletins[{index}]")
        bulletin_id = _text(bulletin.get("bulletin_id"), f"bulletins[{index}].bulletin_id")
        source_id = _text(bulletin.get("source_id"), f"bulletins[{index}].source_id")
        if bulletin_id in bulletin_ids:
            raise BatchError(f"Duplicate bulletin_id at index {index}", "duplicate_bulletin_id")
        bulletin_ids.add(bulletin_id)
        teaching_date = _text(bulletin.get("teaching_date"), f"bulletins[{index}].teaching_date")
        try:
            if not DATE_PATTERN.fullmatch(teaching_date):
                raise ValueError("invalid format")
            date.fromisoformat(teaching_date)
        except ValueError as error:
            raise BatchError(f"bulletins[{index}].teaching_date must be a valid ISO date") from error
        revision = bulletin.get("revision")
        if type(revision) is not int or not 1 <= revision <= 2147483647:
            raise BatchError(f"bulletins[{index}].revision must be a positive 32-bit integer")
        revision_key = (source_id, teaching_date, revision)
        if revision_key in revisions:
            raise BatchError(f"Duplicate source/date/revision at index {index}", "duplicate_revision")
        revisions.add(revision_key)
        _timestamp(bulletin.get("published_at"), f"bulletins[{index}].published_at")
        if not isinstance(bulletin.get("source_format"), str) or bulletin["source_format"] not in SUPPORTED_FORMATS:
            raise BatchError(f"bulletins[{index}].source_format is unsupported")
        if not isinstance(bulletin.get("records"), list):
            raise BatchError(f"bulletins[{index}].records must be an array")
        row_ids: set[str] = set()
        for row_index, value in enumerate(bulletin["records"]):
            record = _object(value, f"bulletins[{index}].records[{row_index}]")
            row_id = _text(record.get("row_id"), f"bulletins[{index}].records[{row_index}].row_id")
            if row_id in row_ids:
                raise BatchError(f"Duplicate row_id at bulletin {index}, row {row_index}", "duplicate_row_id")
            row_ids.add(row_id)
            _object(record.get("payload"), f"bulletins[{index}].records[{row_index}].payload")
    content_hash(batch)
    return batch


def _object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise BatchError("Input JSON contains duplicate object keys", "invalid_json")
        result[key] = value
    return result


def _invalid_json_constant(_value: str) -> None:
    raise BatchError("Invalid JSON number", "invalid_json")


def read_batch(path: Path) -> dict[str, Any]:
    try:
        with path.open(encoding="utf-8") as source:
            value = json.load(source, object_pairs_hook=_object_pairs, parse_constant=_invalid_json_constant)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise BatchError("Could not read a valid UTF-8 JSON batch", "invalid_json") from error
    return _object(value, "batch")


def ingest(connection: psycopg.Connection, value: object) -> dict[str, Any]:
    """Record an attempt and load a batch atomically, including lineage links.

    The connection must use autocommit so the attempt record survives a failed
    data transaction. A hard process termination may leave a run as 'running'.
    """
    if not connection.autocommit:
        raise ValueError("Ingestion requires an autocommit connection")
    run_id = uuid.uuid4()
    with connection.cursor() as cursor:
        cursor.execute("INSERT INTO raw.ingestion_runs (run_id, status) VALUES (%s, 'running')", (run_id,))
    try:
        batch = validate_batch(value)
        batch_id = batch["batch_id"]
        batch_hash = content_hash(batch)
        with connection.cursor() as cursor:
            cursor.execute("UPDATE raw.ingestion_runs SET batch_id = %s WHERE run_id = %s", (batch_id, run_id))
        new_bulletins = reused_bulletins = new_rows = 0
        with connection.transaction():
            with connection.cursor() as cursor:
                # Serialize writers across batches so conflicting revisions cannot race.
                cursor.execute("SELECT pg_advisory_xact_lock(%s)", (637829042,))
                cursor.execute("SELECT content_hash FROM raw.batches WHERE batch_id = %s", (batch_id,))
                existing = cursor.fetchone()
                if existing and existing[0] != batch_hash:
                    raise BatchError("Batch ID already exists with different content", "batch_conflict")
                if not existing:
                    cursor.execute(
                        "INSERT INTO raw.batches (batch_id, content_hash, schema_version, generator_version, generated_at, source_envelope) "
                        "VALUES (%s, %s, %s, %s, %s, %s)",
                        (batch_id, batch_hash, batch["schema_version"], batch["generator_version"],
                         batch["generated_at"], Jsonb(batch)),
                    )
                    for position, bulletin in enumerate(batch["bulletins"]):
                        bulletin_hash = content_hash(bulletin)
                        cursor.execute("SELECT content_hash FROM raw.bulletins WHERE bulletin_id = %s", (bulletin["bulletin_id"],))
                        stored = cursor.fetchone()
                        if stored and stored[0] != bulletin_hash:
                            raise BatchError("Bulletin ID already exists with different content", "bulletin_conflict")
                        if stored:
                            reused_bulletins += 1
                        else:
                            cursor.execute("SELECT bulletin_id FROM raw.bulletins WHERE source_id = %s AND teaching_date = %s AND revision = %s",
                                           (bulletin["source_id"], bulletin["teaching_date"], bulletin["revision"]))
                            if cursor.fetchone():
                                raise BatchError("A different bulletin already uses this source, date, and revision", "revision_conflict")
                            cursor.execute(
                                "INSERT INTO raw.bulletins (bulletin_id, source_id, teaching_date, revision, published_at, source_format, content_hash, source_envelope) "
                                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                                (bulletin["bulletin_id"], bulletin["source_id"], bulletin["teaching_date"],
                                 bulletin["revision"], bulletin["published_at"], bulletin["source_format"], bulletin_hash, Jsonb(bulletin)),
                            )
                            new_bulletins += 1
                            for row_position, record in enumerate(bulletin["records"]):
                                cursor.execute("INSERT INTO raw.bulletin_rows (bulletin_id, row_id, position, payload) VALUES (%s, %s, %s, %s)",
                                               (bulletin["bulletin_id"], record["row_id"], row_position, Jsonb(record["payload"])))
                                new_rows += 1
                        cursor.execute("INSERT INTO raw.batch_bulletins (batch_id, bulletin_id, position) VALUES (%s, %s, %s)",
                                       (batch_id, bulletin["bulletin_id"], position))
                cursor.execute(
                    "UPDATE raw.ingestion_runs SET batch_id = %s, status = 'succeeded', finished_at = now(), "
                    "new_bulletins = %s, reused_bulletins = %s, new_rows = %s WHERE run_id = %s",
                    (batch_id, new_bulletins, reused_bulletins, new_rows, run_id),
                )
        return {"run_id": str(run_id), "batch_id": batch_id, "replayed": bool(existing),
                "new_bulletins": new_bulletins, "reused_bulletins": reused_bulletins, "new_rows": new_rows}
    except Exception as error:
        code = (error.code if isinstance(error, BatchError) else
                "database_error" if isinstance(error, psycopg.Error) else "internal_error")
        try:
            with connection.cursor() as cursor:
                cursor.execute("UPDATE raw.ingestion_runs SET status = 'failed', finished_at = now(), error_code = %s WHERE run_id = %s",
                               (code, run_id))
        except psycopg.Error:
            pass  # The original error is more useful than a secondary logging failure.
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path, help="Path to a synthetic batch.json file")
    args = parser.parse_args(argv)
    try:
        batch = read_batch(args.batch)
        with psycopg.connect(**connection_options(), autocommit=True) as connection:
            result = ingest(connection, batch)
        print(json.dumps(result, sort_keys=True))
        return 0
    except BatchError as error:
        print(f"Ingestion failed ({error.code}): {error}", file=sys.stderr)
    except (psycopg.Error, ValueError) as error:
        # Avoid printing connection details, SQL, source content, or credentials.
        print(f"Ingestion failed: {type(error).__name__}. Check the connection and run database migrations.", file=sys.stderr)
    except Exception as error:
        print(f"Ingestion failed: {type(error).__name__}.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
