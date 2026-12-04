"""Run reproducible synthetic ingestion and transformation without Airflow."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import psycopg

from .db import connection_options, migrate
from .generator import Config, generate
from .ingestion import ingest
from .transform import transform


def synthetic_batch(day: date) -> dict:
    """Use the logical date, not wall time, so task retries replay the same batch."""
    config = Config(seed=42, start_date=day, end_date=day + timedelta(days=6),
                    generated_at=datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc),
                    scenarios=("revision", "missing_code", "invalid_time", "duplicate", "parse_error"))
    return generate(config)[0]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("migrate", "ingest", "transform", "all"))
    parser.add_argument("--date", type=date.fromisoformat, required=True, help="Logical date (YYYY-MM-DD)")
    parser.add_argument("--project-dir", type=Path, default=Path.cwd() / "dbt")
    args = parser.parse_args(argv)
    try:
        with psycopg.connect(**connection_options(), autocommit=True) as conn:
            if args.stage in ("migrate", "all"):
                print(f"Migrations applied: {len(migrate(conn))}", flush=True)
            if args.stage in ("ingest", "all"):
                print(json.dumps(ingest(conn, synthetic_batch(args.date)), sort_keys=True), flush=True)
            if args.stage in ("transform", "all"):
                run_id, code = transform(conn, args.project_dir.resolve(), Path(sys.executable).with_name("dbt"))
                print(f"Transformation {run_id}: {'succeeded' if code == 0 else 'failed'}.", flush=True)
                return code
        return 0
    except (psycopg.Error, ValueError, OSError) as error:
        print(f"Workflow failed: {type(error).__name__}.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
