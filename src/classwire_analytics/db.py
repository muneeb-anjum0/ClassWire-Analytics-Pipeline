"""Check the local PostgreSQL connection and apply versioned SQL migrations."""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
from importlib.resources import files

import psycopg


def connection_options() -> dict[str, object]:
    """Read the same local settings used by Compose, with bounded connection time."""
    return {
        "host": os.getenv("POSTGRES_HOST", "127.0.0.1"),
        "port": int(os.getenv("POSTGRES_PORT", "55432")),
        "dbname": os.getenv("POSTGRES_DB", "classwire_analytics"),
        "user": os.getenv("POSTGRES_USER", "classwire"),
        "password": os.getenv("POSTGRES_PASSWORD", "classwire_local_only"),
        "connect_timeout": 5,
    }


def migrations() -> list[tuple[str, str, str]]:
    """Return packaged migrations in filename order with immutable checksums."""
    directory = files("classwire_analytics").joinpath("migrations")
    result = []
    for path in sorted(directory.iterdir(), key=lambda item: item.name):
        if path.name.endswith(".sql"):
            sql = path.read_text(encoding="utf-8")
            result.append((path.name, sql, hashlib.sha256(sql.encode("utf-8")).hexdigest()))
    return result

def mitigations() -> list[tuple[str, object]]:
    directory = files("classwire_analytics").joinpath("migrations")
    return [(path.name, path.read_text(encoding="utf-8"))
            for path in sorted(directory.iterdir(), key=lambda item: item.name)
            if path.name.endswith(".md")]


def migrate(connection: psycopg.Connection) -> list[str]:
    """Apply all pending migrations atomically and detect altered history."""
    applied = []
    with connection.transaction():
        with connection.cursor() as cursor:
            # Serialize migrations against other invocations on this database.
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", (637829041,))
            cursor.execute("CREATE SCHEMA IF NOT EXISTS raw")
            cursor.execute(
                "CREATE TABLE IF NOT EXISTS raw.schema_migrations "
                "(version text PRIMARY KEY, checksum text NOT NULL, "
                "applied_at timestamptz NOT NULL DEFAULT now())"
            )
            for name, sql, checksum in migrations():
                cursor.execute("SELECT checksum FROM raw.schema_migrations WHERE version = %s", (name,))
                existing = cursor.fetchone()
                if existing:
                    if existing[0] != checksum:
                        raise ValueError(f"Migration checksum changed: {name}")
                    continue
                cursor.execute(sql)
                cursor.execute(
                    "INSERT INTO raw.schema_migrations (version, checksum) VALUES (%s, %s)",
                    (name, checksum),
                )
                applied.append(name)
    return applied


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "migrate"))
    args = parser.parse_args()
    try:
        with psycopg.connect(**connection_options(), autocommit=True) as connection:
            if args.command == "check":
                with connection.cursor() as cursor:
                    cursor.execute("SELECT current_database(), current_user")
                    database, user = cursor.fetchone()
                print(f"Connected to database {database!r} as {user!r}.")
            else:
                applied = migrate(connection)
                print(f"Applied {len(applied)} migration(s)." if applied else "Database is up to date.")
        return 0
    except (psycopg.Error, ValueError) as error:
        print(f"Database {args.command} failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
