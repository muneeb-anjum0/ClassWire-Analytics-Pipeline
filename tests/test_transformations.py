import copy
import os
import sys
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import psycopg
import pytest

from classwire_analytics.db import connection_options, migrate
from classwire_analytics.generator import _encode_payload
from classwire_analytics.ingestion import BatchError, ingest
from classwire_analytics.transform import transform

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.getenv("CLASSWIRE_TEST_DATABASE") != "1", reason="requires a dedicated test database"),
]

PROJECT = Path(__file__).resolve().parents[1] / "dbt"
DBT = Path(sys.executable).with_name("dbt")


def class_row(code, start, end, *, section="SYN-01A", faculty="FAC-1", room="R1", mode="in_person", name="Fictional Course"):
    return {"course_code": code, "course_name": name, "section_code": section,
            "faculty_id": faculty, "room_id": room, "delivery_mode": mode,
            "start_time": start, "end_time": end}


def make_bulletin(source, day, revision, rows, fmt="json_table"):
    return {"bulletin_id": f"{source}-{day}-{revision}", "source_id": source,
            "teaching_date": day, "revision": revision, "published_at": "2026-01-01T00:00:00Z",
            "source_format": fmt,
            "records": [{"row_id": f"row-{i:03d}", "payload": _encode_payload(row, fmt)}
                        for i, row in enumerate(rows, 1)]}


def make_batch(bulletins):
    return {"schema_version": "1.0", "batch_id": str(uuid.uuid4()), "generator_version": "test",
            "seed": 1, "generated_at": "2026-01-01T00:00:00Z", "bulletins": bulletins}


@pytest.fixture
def database():
    with psycopg.connect(**connection_options(), autocommit=True) as connection:
        migrate(connection)
        yield connection


def test_dbt_models_revisions_quality_formats_and_time_intervals(database):
    if not DBT.is_file():
        pytest.fail("dbt is required for transformation integration tests")
    source = "synthetic-test-" + str(uuid.uuid4())
    rows = [
        class_row("SYN 101", "07:30", "09:00"),
        class_row("SYN 102", "08:30", "09:30", section="SYN-02A"),
        class_row("SYN 103", "09:30", "10:00", section="SYN-03A"),
        class_row("SYN 104", "08:45", "09:00", section="SYN-04A"),
        class_row("SYN 105", "10:00", "11:00", section="SYN-05A", faculty="FAC-2", mode="online"),
        class_row("SYN 106", "22:00", "23:00", section="SYN-06A", faculty="FAC-3"),
    ]
    invalid_code = class_row("", "12:00", "13:00")
    earlier = make_bulletin(source, "2026-02-01", 1, [class_row("OLD", "08:00", "09:00")])
    current = make_bulletin(source, "2026-02-01", 2, rows)
    broken = make_bulletin(source, "2026-02-01", 3, [invalid_code])
    day2_original = make_bulletin(source, "2026-02-02", 1, [class_row("OLD", "08:00", "09:00")])
    day2_empty = make_bulletin(source, "2026-02-02", 2, [])
    no_valid = make_bulletin(source, "2026-02-03", 1, [rows[0]])
    no_valid["records"][0]["payload"] = {"cells": "invalid"}
    html = make_bulletin(source, "2026-02-04", 1,
                         [class_row("SYN 201", "08:00", "09:00", name="Data & <Design>")], "html_table")
    plain = make_bulletin(source, "2026-02-05", 1,
                          [class_row("SYN 202", "08:00", "09:00", name="Plain text")], "plain_text")
    invalid_html = make_bulletin(source, "2026-02-06", 1, [rows[0]], "html_table")
    invalid_html["records"][0]["payload"] = {"html": "<tr><td>broken"}
    invalid_plain = make_bulletin(source, "2026-02-07", 1, [rows[0]], "plain_text")
    invalid_plain["records"][0]["payload"] = {"text": "too\tfew\tcolumns"}
    duplicate = make_bulletin(source, "2026-02-08", 1, [rows[0], {**rows[0], "course_code": "syn-101", "section_code": "SYN 01A"}])
    invalid_fields = make_bulletin(source, "2026-02-09", 1,
                                   [class_row("SYN 999", "10:00", "10:00", faculty="", mode="hybrid")])
    other_source = make_bulletin(source + "-other", "2026-02-01", 1, [rows[0]])
    batch = make_batch([earlier, current, broken, day2_original, day2_empty, no_valid,
                        html, plain, invalid_html, invalid_plain, duplicate, invalid_fields, other_source])
    ingest(database, batch)
    reused = make_batch([broken])
    ingest(database, reused)

    run_id, code = transform(database, PROJECT, DBT)
    assert code == 0
    with database.cursor() as cursor:
        cursor.execute("SELECT status FROM raw.transformation_runs WHERE run_id = %s", (run_id,))
        assert cursor.fetchone() == ("succeeded",)
        cursor.execute("SELECT data_status, last_successful_run_id FROM marts.mart_pipeline_status")
        assert cursor.fetchone() == ("fresh", run_id)
        cursor.execute("SELECT teaching_date, revision FROM intermediate.int_current_bulletins WHERE source_id = %s ORDER BY teaching_date", (source,))
        assert cursor.fetchall() == [(date(2026, 2, 1), 2), (date(2026, 2, 2), 2),
                                     (date(2026, 2, 4), 1), (date(2026, 2, 5), 1)]
        cursor.execute("SELECT course_name FROM marts.fct_class_occurrences WHERE source_id = %s AND teaching_date = '2026-02-04'", (source,))
        assert cursor.fetchone() == ("Data & <Design>",)
        cursor.execute("SELECT count(*) FROM marts.fct_class_occurrences WHERE source_id = %s AND teaching_date = '2026-02-02'", (source,))
        assert cursor.fetchone()[0] == 0
        cursor.execute("SELECT occupied_minutes, available_minutes, utilization_percent, overlap_pair_count FROM marts.mart_room_utilization WHERE source_id = %s AND teaching_date = '2026-02-01' AND room_id = 'R1'", (source,))
        assert cursor.fetchone() == (120, Decimal("810"), Decimal("14.81"), 3)
        cursor.execute("SELECT count(*), min(overlap_minutes), max(overlap_minutes) FROM marts.mart_faculty_conflicts WHERE source_id = %s AND teaching_date = '2026-02-01'", (source,))
        assert cursor.fetchone() == (3, Decimal("15"), Decimal("30"))
        cursor.execute("SELECT count(*) FROM marts.mart_faculty_conflicts WHERE source_id = %s", (source + "-other",))
        assert cursor.fetchone()[0] == 0
        cursor.execute("SELECT issue_code, count(*) FROM marts.mart_quality_issues WHERE source_id = %s AND batch_id = %s GROUP BY issue_code", (source, batch["batch_id"]))
        issues = dict(cursor.fetchall())
        assert issues["missing_course_code"] == 1
        assert issues["parse_error"] == 3
        assert issues["duplicate_class"] == 2
        assert issues["invalid_time"] == 1
        assert issues["missing_faculty_id"] == 1
        assert issues["invalid_delivery_mode"] == 1
        assert issues["no_eligible_snapshot"] == 5
        cursor.execute("SELECT issue_count, affected_row_count, bulletin_issue_count FROM marts.mart_quality_summary WHERE batch_id = %s AND issue_code = 'duplicate_class'", (batch["batch_id"],))
        assert cursor.fetchone() == (2, 2, 0)
        cursor.execute("SELECT count(*) FROM marts.mart_quality_issues WHERE batch_id = %s AND issue_code = 'missing_course_code'", (reused["batch_id"],))
        assert cursor.fetchone()[0] == 1
        cursor.execute("SELECT bulletin_id, row_id, course_code_normalized FROM marts.fct_class_occurrences WHERE source_id = %s ORDER BY bulletin_id, row_id", (source,))
        expected_facts = cursor.fetchall()

    # A failing dbt test must create a failed run; a later successful run can recover.
    failed_id, code = transform(database, PROJECT, DBT, '{"campus_open":"22:00", "campus_close":"08:00"}')
    assert code != 0
    with database.cursor() as cursor:
        cursor.execute("SELECT status, error_code FROM raw.transformation_runs WHERE run_id = %s", (failed_id,))
        assert cursor.fetchone() == ("failed", "dbt_failed")
        cursor.execute("SELECT data_status, last_successful_run_id FROM marts.mart_pipeline_status")
        assert cursor.fetchone() == ("failed", run_id)
    recovered_id, code = transform(database, PROJECT, DBT)
    assert code == 0
    with database.cursor() as cursor:
        cursor.execute("SELECT status FROM raw.transformation_runs WHERE run_id = %s", (recovered_id,))
        assert cursor.fetchone() == ("succeeded",)
        cursor.execute("SELECT bulletin_id, row_id, course_code_normalized FROM marts.fct_class_occurrences WHERE source_id = %s ORDER BY bulletin_id, row_id", (source,))
        assert cursor.fetchall() == expected_facts
    invalid_batch = make_batch([copy.deepcopy(current)])
    invalid_batch["bulletins"][0]["revision"] = 0
    with pytest.raises(BatchError):
        ingest(database, invalid_batch)
    with database.cursor() as cursor:
        cursor.execute("SELECT data_status, last_ingestion_error_code FROM marts.mart_pipeline_status")
        assert cursor.fetchone() == ("ingestion_failed", "invalid_envelope")
    ingest(database, make_batch([current]))
    with database.cursor() as cursor:
        cursor.execute("SELECT data_status FROM marts.mart_pipeline_status")
        assert cursor.fetchone() == ("stale",)


def test_parser_rejects_bad_shapes_without_aborting(database):
    values = [
        ("json_table", {"cells": "not-an-object"}),
        ("plain_text", {"text": "too\tfew"}),
        ("html_table", {"html": "<tr>" + "<td>&bogus;</td>" * 8 + "</tr>"}),
        ("html_table", {"html": "<tr>" + "<td><b>nested</b></td>" * 8 + "</tr>"}),
    ]
    from psycopg.types.json import Jsonb

    with database.cursor() as cursor:
        for fmt, payload in values:
            cursor.execute("SELECT raw.parse_synthetic_payload(%s, %s)", (fmt, Jsonb(payload)))
            assert cursor.fetchone() == (None,)


def test_ingestion_waits_for_transform_lock(database, monkeypatch):
    started, release = threading.Event(), threading.Event()

    def paused_build(*_args, **_kwargs):
        started.set()
        assert release.wait(timeout=10)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr("classwire_analytics.transform.subprocess.run", paused_build)
    bulletin = make_bulletin("lock-test-" + str(uuid.uuid4()), "2026-02-01", 1,
                             [class_row("SYN 001", "08:00", "09:00")])

    def build():
        with psycopg.connect(**connection_options(), autocommit=True) as connection:
            return transform(connection, PROJECT, DBT)

    def load():
        with psycopg.connect(**connection_options(), autocommit=True) as connection:
            return ingest(connection, make_batch([bulletin]))

    with ThreadPoolExecutor(max_workers=2) as pool:
        building = pool.submit(build)
        try:
            assert started.wait(timeout=5)
            loading = pool.submit(load)
            with pytest.raises(TimeoutError):
                loading.result(timeout=0.25)
        finally:
            release.set()
        assert building.result(timeout=5)[1] == 0
        assert loading.result(timeout=5)["new_bulletins"] == 1


def test_dashboard_reads_only_fresh_unlocked_data(database):
    from classwire_analytics.dashboard_data import load_snapshot

    source = "dashboard-" + str(uuid.uuid4())
    bulletin = make_bulletin(source, "2026-02-01", 1, [class_row("SYN 201", "08:00", "09:00")])
    ingest(database, make_batch([bulletin]))
    assert transform(database, PROJECT, DBT)[1] == 0
    result = load_snapshot()
    assert result["status"]["data_status"] == "fresh"
    assert any(row["source_id"] == source for row in result["tables"]["classes"])
    with database.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_lock(%s)", (637829042,))
        try:
            assert load_snapshot()["status"]["data_status"] == "busy"
        finally:
            cursor.execute("SELECT pg_advisory_unlock(%s)", (637829042,))
    ingest(database, make_batch([]))
    result = load_snapshot()
    assert result["status"]["data_status"] == "stale"
    assert result["tables"] == {}
