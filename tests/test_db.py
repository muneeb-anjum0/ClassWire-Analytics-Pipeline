import os

import psycopg
import pytest

from classwire_analytics.db import connection_options, migrate, migrations


def test_connection_configuration_uses_explicit_settings(monkeypatch):
    monkeypatch.setenv("POSTGRES_HOST", "localhost")
    monkeypatch.setenv("POSTGRES_PORT", "55433")
    monkeypatch.setenv("POSTGRES_DB", "test_database")
    monkeypatch.setenv("POSTGRES_USER", "test_user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test_password")
    assert connection_options() == {
        "host": "localhost", "port": 55433, "dbname": "test_database",
        "user": "test_user", "password": "test_password", "connect_timeout": 5,
    }


def test_packaged_migration_is_ordered_and_has_checksum():
    items = migrations()
    assert [name for name, _, _ in items] == ["001_create_schemas.sql", "002_ingestion.sql", "003_parse_payload.sql", "004_transformation_runs.sql", "005_ai_repairs.sql", "006_source_sync_status.sql"]
    assert len(items[0][2]) == 64
    assert "CREATE SCHEMA IF NOT EXISTS staging" in items[0][1]


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("CLASSWIRE_TEST_DATABASE") != "1", reason="requires a dedicated test database")
def test_migrations_are_atomic_idempotent_and_detect_changed_history(monkeypatch):
    with psycopg.connect(**connection_options(), autocommit=True) as connection:
        # The test database is explicitly dedicated and may already be migrated.
        migrate(connection)
        assert migrate(connection) == []
        with connection.cursor() as cursor:
            cursor.execute("SELECT schema_name FROM information_schema.schemata WHERE schema_name = ANY(%s)",
                           (["raw", "staging", "intermediate", "marts"],))
            assert {row[0] for row in cursor.fetchall()} == {"raw", "staging", "intermediate", "marts"}

        original = migrations()
        monkeypatch.setattr("classwire_analytics.db.migrations", lambda: [(original[0][0], original[0][1], "wrong")])
        with pytest.raises(ValueError, match="checksum changed"):
            migrate(connection)

        monkeypatch.setattr("classwire_analytics.db.migrations", lambda: [
            ("999_test_rollback.sql", "CREATE TABLE raw.migration_rollback_probe (id integer); SELECT 1 / 0;", "test"),
        ])
        with pytest.raises(psycopg.Error):
            migrate(connection)
        with connection.cursor() as cursor:
            cursor.execute("SELECT to_regclass('raw.migration_rollback_probe')")
            assert cursor.fetchone()[0] is None
            cursor.execute("SELECT count(*) FROM raw.schema_migrations WHERE version = %s", ("999_test_rollback.sql",))
            assert cursor.fetchone()[0] == 0
