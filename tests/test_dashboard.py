from datetime import date, time
from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "dashboard" / "app.py"


def snapshot(status="fresh"):
    return {"status": {"data_status": status, "last_run_status": "succeeded"},
            "tables": {name: [] for name in ("classes", "courses", "rooms", "conflicts", "quality")},
            "truncated": []}


def test_empty_dashboard_and_nonfresh_guard(monkeypatch):
    monkeypatch.setattr("classwire_analytics.dashboard_data.load_snapshot", lambda: snapshot())
    app = AppTest.from_file(str(APP)).run()
    assert not app.exception
    assert any("No current class" in item.value for item in app.info)
    monkeypatch.setattr("classwire_analytics.dashboard_data.load_snapshot", lambda: snapshot("failed"))
    app = AppTest.from_file(str(APP)).run()
    assert not app.exception
    assert any("partially updated" in item.value for item in app.warning)
    assert len(app.tabs) == 0


def test_quality_without_current_classes_is_filterable(monkeypatch):
    data = snapshot()
    data["tables"]["quality"] = [{"teaching_date": date(2026, 1, 1), "source_id": "fictional",
        "source_format": "json_table", "issue_code": "parse_error", "explanation": "Invalid row",
        "batch_id": "batch", "bulletin_id": "bulletin", "row_id": "row"}]
    monkeypatch.setattr("classwire_analytics.dashboard_data.load_snapshot", lambda: data)
    app = AppTest.from_file(str(APP)).run()
    assert not app.exception
    assert "fictional" in app.selectbox[0].options
    assert len(app.dataframe) == 1


def test_database_failure_does_not_expose_exception(monkeypatch):
    import psycopg
    def fail():
        raise psycopg.OperationalError("sensitive connection details")
    monkeypatch.setattr("classwire_analytics.dashboard_data.load_snapshot", fail)
    app = AppTest.from_file(str(APP)).run()
    assert not app.exception
    assert "unavailable" in app.error[0].value
    assert "sensitive" not in app.error[0].value


def test_populated_dashboard_filters_analytics(monkeypatch):
    data = snapshot()
    day = date(2026, 1, 1)
    data["tables"]["classes"] = [{"teaching_date": day, "start_time": time(8), "end_time": time(9),
        "course_code": "SYN 1", "course_name": "Fictional", "section_code": "S1", "faculty_id": "F1",
        "room_id": "R1", "delivery_mode": "in_person", "source_id": "source-a"}]
    data["tables"]["courses"] = [{"teaching_date": day, "course_code": "SYN 1", "class_count": 1, "source_id": "source-a"}]
    data["tables"]["rooms"] = [{"teaching_date": day, "room_id": "R1", "class_count": 1, "occupied_minutes": 60,
        "available_minutes": 810, "utilization_percent": 7.41, "overlap_pair_count": 0, "source_id": "source-a"}]
    monkeypatch.setattr("classwire_analytics.dashboard_data.load_snapshot", lambda: data)
    app = AppTest.from_file(str(APP)).run()
    assert not app.exception
    assert len(app.tabs) == 5
    assert app.metric[0].value == "1"
    app.text_input[0].set_value("no such course").run()
    assert not app.exception
    assert any("No matching records" in item.value for item in app.info)
    assert app.metric[0].value == "1"
