import copy
import json
import os
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone

import psycopg
import pytest

from classwire_analytics.db import connection_options, migrate
from classwire_analytics.generator import Config, generate
from classwire_analytics.ingestion import BatchError, content_hash, ingest, read_batch, validate_batch


@pytest.fixture
def batch():
    data, _ = generate(Config(seed=44, start_date=date(2026, 1, 5), end_date=date(2026, 1, 7),
                              generated_at=datetime(2026, 1, 1, tzinfo=timezone.utc)))
    # Each test gets its own source namespace without deleting other test data.
    suffix = str(uuid.uuid4())
    data["batch_id"] += suffix
    for bulletin in data["bulletins"]:
        bulletin["bulletin_id"] += suffix
        bulletin["source_id"] += suffix
    return data


def test_validation_accepts_malformed_payloads_but_not_invalid_envelopes(batch):
    assert validate_batch(batch) is batch
    bad = copy.deepcopy(batch)
    bad["bulletins"][0]["records"][0]["payload"] = "not an object"
    with pytest.raises(BatchError, match="payload must be an object"):
        validate_batch(bad)


@pytest.mark.parametrize("mutate,code", [
    (lambda b: b.update(schema_version="2"), "invalid_envelope"),
    (lambda b: b.update(batch_id=" "), "invalid_envelope"),
    (lambda b: b.update(seed=True), "invalid_envelope"),
    (lambda b: b.update(generated_at="2026-01-01T00:00:00"), "invalid_envelope"),
    (lambda b: b["bulletins"][0].update(teaching_date="2026-02-30"), "invalid_envelope"),
    (lambda b: b["bulletins"][0].update(revision=True), "invalid_envelope"),
    (lambda b: b["bulletins"][0].update(source_format=[]), "invalid_envelope"),
    (lambda b: b["bulletins"].append(copy.deepcopy(b["bulletins"][0])), "duplicate_bulletin_id"),
    (lambda b: b["bulletins"][0]["records"].append(copy.deepcopy(b["bulletins"][0]["records"][0])), "duplicate_row_id"),
])
def test_invalid_envelopes_are_rejected(batch, mutate, code):
    mutate(batch)
    with pytest.raises(BatchError) as error:
        validate_batch(batch)
    assert error.value.code == code


def test_duplicate_revision_with_distinct_ids_is_rejected(batch):
    another = copy.deepcopy(batch["bulletins"][0])
    another["bulletin_id"] += "-another"
    batch["bulletins"].append(another)
    with pytest.raises(BatchError) as error:
        validate_batch(batch)
    assert error.value.code == "duplicate_revision"


def test_hash_is_canonical_and_json_reader_rejects_duplicate_keys(tmp_path):
    assert content_hash({"b": 2, "a": 1}) == content_hash({"a": 1, "b": 2})
    path = tmp_path / "batch.json"
    path.write_text('{"batch_id":"first","batch_id":"second"}', encoding="utf-8")
    with pytest.raises(BatchError, match="duplicate object keys"):
        read_batch(path)


requires_database = pytest.mark.skipif(os.getenv("CLASSWIRE_TEST_DATABASE") != "1", reason="requires a dedicated test database")


@pytest.fixture
def database():
    with psycopg.connect(**connection_options(), autocommit=True) as connection:
        migrate(connection)
        yield connection


@pytest.mark.integration
@requires_database
def test_load_replay_and_cross_batch_lineage(database, batch):
    loaded = ingest(database, batch)
    assert loaded["new_bulletins"] == len(batch["bulletins"])
    assert loaded["new_rows"] == sum(len(item["records"]) for item in batch["bulletins"])
    replay = ingest(database, copy.deepcopy(batch))
    assert replay["replayed"] and replay["new_bulletins"] == replay["new_rows"] == 0

    second = copy.deepcopy(batch)
    second["batch_id"] += "-second"
    second["bulletins"] = second["bulletins"][:1]
    reused = ingest(database, second)
    assert reused["reused_bulletins"] == 1 and reused["new_rows"] == 0
    bulletin = second["bulletins"][0]
    with database.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM raw.batch_bulletins WHERE bulletin_id = %s", (bulletin["bulletin_id"],))
        assert cursor.fetchone()[0] == 2
        cursor.execute("SELECT count(*), min(payload::text) FROM raw.bulletin_rows WHERE bulletin_id = %s", (bulletin["bulletin_id"],))
        assert cursor.fetchone()[0] == len(bulletin["records"])
        cursor.execute("SELECT source_envelope FROM raw.batches WHERE batch_id = %s", (batch["batch_id"],))
        assert cursor.fetchone()[0] == batch
        cursor.execute("SELECT status, count(*) FROM raw.ingestion_runs WHERE batch_id = %s GROUP BY status", (batch["batch_id"],))
        assert cursor.fetchall() == [("succeeded", 2)]


@pytest.mark.integration
@requires_database
@pytest.mark.parametrize("conflict_type", ["batch", "bulletin", "revision"])
def test_conflict_rolls_back_entire_batch_and_records_failure(database, batch, conflict_type):
    ingest(database, batch)
    bad = copy.deepcopy(batch)
    expected_code = f"{conflict_type}_conflict"
    if conflict_type == "batch":
        bad["seed"] += 1
    else:
        bad["batch_id"] += "-conflict"
        # Put a new bulletin before the conflict to check the whole transaction rolls back.
        fresh = copy.deepcopy(bad["bulletins"][0])
        fresh["bulletin_id"] += "-fresh"
        fresh["revision"] = 100
        bad["bulletins"].insert(0, fresh)
        if conflict_type == "bulletin":
            bad["bulletins"][1]["records"][0]["payload"]["extra"] = "changed"
        else:
            bad["bulletins"][1]["bulletin_id"] += "-different"
    with pytest.raises(BatchError) as error:
        ingest(database, bad)
    assert error.value.code == expected_code
    with database.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM raw.ingestion_runs WHERE status = 'failed' AND error_code = %s AND batch_id = %s", (expected_code, bad["batch_id"]))
        assert cursor.fetchone()[0] >= 1
        if conflict_type != "batch":
            cursor.execute("SELECT count(*) FROM raw.batches WHERE batch_id = %s", (bad["batch_id"],))
            assert cursor.fetchone()[0] == 0
            cursor.execute("SELECT count(*) FROM raw.bulletins WHERE bulletin_id = %s", (fresh["bulletin_id"],))
            assert cursor.fetchone()[0] == 0


@pytest.mark.integration
@requires_database
def test_invalid_envelope_records_a_failed_run_without_loading_data(database, batch):
    batch["bulletins"][0]["revision"] = 0
    with pytest.raises(BatchError):
        ingest(database, batch)
    with database.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM raw.batches WHERE batch_id = %s", (batch["batch_id"],))
        assert cursor.fetchone()[0] == 0
        cursor.execute("SELECT count(*) FROM raw.ingestion_runs WHERE status = 'failed' AND error_code = 'invalid_envelope'")
        assert cursor.fetchone()[0] >= 1


@pytest.mark.integration
@requires_database
def test_database_error_rolls_back_raw_data_and_records_failure(database, batch):
    # PostgreSQL jsonb rejects NUL even when it appears in an otherwise valid JSON string.
    batch["bulletins"][0]["records"][0]["payload"]["raw_text"] = "bad\x00value"
    with pytest.raises(psycopg.Error):
        ingest(database, batch)
    with database.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM raw.batches WHERE batch_id = %s", (batch["batch_id"],))
        assert cursor.fetchone()[0] == 0
        cursor.execute("SELECT status, error_code FROM raw.ingestion_runs WHERE batch_id = %s", (batch["batch_id"],))
        assert cursor.fetchone() == ("failed", "database_error")


@pytest.mark.integration
@requires_database
def test_concurrent_loads_share_existing_bulletins(database, batch):
    batches = [copy.deepcopy(batch), copy.deepcopy(batch)]
    batches[1]["batch_id"] += "-other"

    def load(value):
        with psycopg.connect(**connection_options(), autocommit=True) as connection:
            return ingest(connection, value)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(load, batches))
    assert sorted(result["new_bulletins"] for result in results) == [0, len(batch["bulletins"])]
    assert sorted(result["reused_bulletins"] for result in results) == [0, len(batch["bulletins"])]


@pytest.mark.integration
@requires_database
def test_cli_loads_generated_batch_without_manifest(database, tmp_path, batch):
    path = tmp_path / "batch.json"
    path.write_text(json.dumps(batch), encoding="utf-8")
    process = subprocess.run([sys.executable, "-m", "classwire_analytics.ingestion", str(path)],
                             capture_output=True, text=True, check=False)
    assert process.returncode == 0, process.stderr
    assert json.loads(process.stdout)["batch_id"] == batch["batch_id"]
