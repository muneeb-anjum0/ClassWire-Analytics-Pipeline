"""Run and track the dbt build against the local analytics database."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import uuid
from pathlib import Path

import psycopg

from .db import connection_options


def transform(connection: psycopg.Connection, project_dir: Path, dbt_executable: Path,
              variables: str | None = None) -> tuple[uuid.UUID, int]:
    """Record the build and block ingestion until its dbt tasks finish.

    dbt commits models individually. A failed build is recorded as failed;
    consumers must check this status before presenting the resulting tables.
    """
    if not connection.autocommit:
        raise ValueError("Transformation requires an autocommit connection")
    run_id = uuid.uuid4()
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_lock(%s)", (637829042,))
        try:
            cursor.execute("INSERT INTO raw.transformation_runs (run_id, status, input_batch_count) "
                           "SELECT %s, 'running', count(*) FROM raw.batches", (run_id,))
            command = [str(dbt_executable), "build", "--project-dir", str(project_dir),
                       "--profiles-dir", str(project_dir), "--no-partial-parse"]
            if variables is not None:
                command.extend(["--vars", variables])
            env = {**os.environ, "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"}
            try:
                outcome = subprocess.run(command, env=env, check=False)
                returncode = outcome.returncode
                error_code = None if returncode == 0 else "dbt_failed"
            except OSError:
                returncode = 1
                error_code = "dbt_unavailable"
            except KeyboardInterrupt:
                returncode = 130
                error_code = "interrupted"
            cursor.execute("UPDATE raw.transformation_runs SET status = %s, finished_at = now(), error_code = %s WHERE run_id = %s",
                           ("succeeded" if returncode == 0 else "failed", error_code, run_id))
            return run_id, returncode
        finally:
            cursor.execute("SELECT pg_advisory_unlock(%s)", (637829042,))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", type=Path, default=Path.cwd() / "dbt")
    parser.add_argument("--vars", help="Optional dbt variable overrides in YAML or JSON")
    args = parser.parse_args(argv)
    try:
        with psycopg.connect(**connection_options(), autocommit=True) as connection:
            run_id, code = transform(connection, args.project_dir.resolve(),
                                     Path(sys.executable).with_name("dbt"), args.vars)
        print(f"Transformation {run_id}: {'succeeded' if code == 0 else 'failed'}.", flush=True)
        return code
    except (psycopg.Error, ValueError) as error:
        print(f"Transformation failed: {type(error).__name__}. Check the database and migrations.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
