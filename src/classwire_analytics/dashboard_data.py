"""Read a consistent, recorded analytics snapshot for the dashboard."""
from __future__ import annotations

import psycopg
from psycopg.rows import dict_row

from .db import connection_options

LOCK_KEY = 637829042
ROW_LIMIT = 5000
QUERIES = {
    "classes": "SELECT * FROM marts.fct_class_occurrences ORDER BY teaching_date DESC, start_time, source_id LIMIT %s",
    "courses": "SELECT * FROM marts.mart_classes_by_course_day ORDER BY teaching_date DESC, course_code, source_id LIMIT %s",
    "rooms": "SELECT * FROM marts.mart_room_utilization ORDER BY teaching_date DESC, utilization_percent DESC, source_id LIMIT %s",
    "conflicts": "SELECT * FROM marts.mart_faculty_conflicts ORDER BY teaching_date DESC, faculty_id, source_id LIMIT %s",
    "quality": "SELECT * FROM marts.mart_quality_issues ORDER BY teaching_date DESC, source_id, bulletin_id, row_id LIMIT %s",
}


def load_snapshot() -> dict:
    """Read status and marts under the loader's shared lock, without waiting for a build.

    Non-fresh data is deliberately not returned: dbt commits its models separately.
    """
    with psycopg.connect(**connection_options(), row_factory=dict_row) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            cursor.execute("SELECT pg_try_advisory_xact_lock_shared(%s) AS acquired", (LOCK_KEY,))
            if not cursor.fetchone()["acquired"]:
                return {"status": {"data_status": "busy"}, "tables": {}, "truncated": []}
            cursor.execute("SELECT * FROM marts.mart_pipeline_status")
            status = cursor.fetchone()
            if status is None or status["data_status"] != "fresh":
                return {"status": status or {"data_status": "unknown"}, "tables": {}, "truncated": []}
            tables, truncated = {}, []
            for name, query in QUERIES.items():
                cursor.execute(query, (ROW_LIMIT + 1,))
                rows = cursor.fetchall()
                if len(rows) > ROW_LIMIT:
                    truncated.append(name)
                tables[name] = rows[:ROW_LIMIT]
            return {"status": status, "tables": tables, "truncated": truncated}
