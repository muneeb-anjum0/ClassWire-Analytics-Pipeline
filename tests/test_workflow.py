from datetime import date
import os
from pathlib import Path
import subprocess
import sys

import psycopg
import pytest

from classwire_analytics.db import connection_options
from classwire_analytics.workflow import synthetic_batch


def test_daily_batch_is_deterministic_and_contains_quality_scenarios():
    first = synthetic_batch(date(2026, 5, 1))
    assert first == synthetic_batch(date(2026, 5, 1))
    assert first["batch_id"] != synthetic_batch(date(2026, 5, 2))["batch_id"]
    assert len(first["bulletins"]) == 12
    assert any(b["records"] and b["records"][0]["payload"].get("cells") == "not-an-object" for b in first["bulletins"])


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("CLASSWIRE_TEST_DATABASE") != "1", reason="requires a dedicated test database")
def test_standalone_workflow_retry_and_recovery():
    day = date(2026, 7, 17)
    project = Path(__file__).resolve().parents[1]
    command = [sys.executable, "-m", "classwire_analytics.workflow", "all", "--date", str(day), "--project-dir", str(project / "dbt")]
    first = subprocess.run(command, cwd=project, capture_output=True, text=True)
    assert first.returncode == 0, first.stderr
    second = subprocess.run(command, cwd=project, capture_output=True, text=True)
    assert second.returncode == 0, second.stderr
    assert '"replayed": true' in second.stdout
    from classwire_analytics.transform import transform
    with psycopg.connect(**connection_options(), autocommit=True) as conn:
        run_id, code = transform(conn, project / "dbt", Path(sys.executable).with_name("dbt"), '{"campus_open":"22:00", "campus_close":"08:00"}')
        assert code != 0
        with conn.cursor() as cursor:
            cursor.execute("SELECT data_status FROM marts.mart_pipeline_status")
            assert cursor.fetchone()[0] == "failed"
        recovered = subprocess.run(command, cwd=project, capture_output=True, text=True)
        assert recovered.returncode == 0, recovered.stderr
        with conn.cursor() as cursor:
            cursor.execute("SELECT data_status FROM marts.mart_pipeline_status")
            assert cursor.fetchone()[0] == "fresh"
