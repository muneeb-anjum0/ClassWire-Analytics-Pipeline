"""Read a consistent, recorded analytics snapshot for the dashboard."""
from __future__ import annotations

import psycopg
from psycopg.rows import dict_row

from .db import connection_options

LOCK_KEY = 637829042
ROW_LIMIT = 5000
QUERIES = {
    "invalid": """WITH latest AS (SELECT DISTINCT ON (source_id,teaching_date) bulletin_id FROM raw.bulletins ORDER BY source_id,teaching_date,revision DESC)
      SELECT r.source_id,r.teaching_date,r.row_id,r.course_name,r.course_code,r.section_code,r.faculty_id,r.room_name,r.campus,r.start_text,r.end_text,
        string_agg(DISTINCT i.issue_code, ', ' ORDER BY i.issue_code) AS findings,
        r.payload->'ai_review'->>'status' AS ai_review,
        r.payload->'source_fields' AS original_source
      FROM staging.stg_timetable_rows r JOIN latest USING(bulletin_id)
      JOIN staging.stg_row_issues i USING(bulletin_id,row_id)
      GROUP BY r.source_id,r.teaching_date,r.row_id,r.course_name,r.course_code,r.section_code,r.faculty_id,r.room_name,r.campus,r.start_text,r.end_text,r.payload
      ORDER BY r.teaching_date DESC,r.row_id LIMIT %s""",
    "repairs": """WITH latest AS (SELECT DISTINCT ON (source_id,teaching_date) * FROM raw.bulletins ORDER BY source_id,teaching_date,revision DESC)
        SELECT b.source_id,b.teaching_date,r.row_id,r.payload->'cells'->>'course_name' AS course,
          r.payload->'ai_review'->>'status' AS decision,
          r.payload->'ai_review'->>'model' AS model,
          r.payload->'ai_review'->'patch' AS correction,
          r.payload->'ai_review'->'issues_before' AS findings
        FROM latest b JOIN raw.bulletin_rows r USING(bulletin_id)
        WHERE r.payload ? 'ai_review' ORDER BY b.teaching_date DESC,r.row_id LIMIT %s""",
    "classes": "SELECT * FROM marts.fct_class_occurrences ORDER BY teaching_date DESC, start_time, source_id LIMIT %s",
    "courses": "SELECT * FROM marts.mart_classes_by_course_day ORDER BY teaching_date DESC, course_code, source_id LIMIT %s",
    "rooms": "SELECT * FROM marts.mart_room_utilization ORDER BY teaching_date DESC, utilization_percent DESC, source_id LIMIT %s",
    "conflicts": "SELECT * FROM marts.mart_faculty_conflicts ORDER BY teaching_date DESC, faculty_id, source_id LIMIT %s",
    "quality": """WITH latest AS (
        SELECT DISTINCT ON (source_id, teaching_date) bulletin_id FROM raw.bulletins
        ORDER BY source_id, teaching_date, revision DESC
    ) SELECT DISTINCT i.teaching_date, i.source_id, i.bulletin_id, i.row_id, i.issue_code,
        i.explanation, r.course_name, r.section_code, r.course_code,
        rr.payload->'ai_review'->>'status' as ai_review
      FROM marts.mart_quality_issues i JOIN latest USING (bulletin_id)
      LEFT JOIN staging.stg_timetable_rows r USING (bulletin_id, row_id)
      LEFT JOIN raw.bulletin_rows rr USING (bulletin_id, row_id)
      ORDER BY i.teaching_date DESC, i.source_id, i.bulletin_id, i.row_id LIMIT %s""",
}


def load_snapshot() -> dict:
    """Read status and marts under the loader's shared lock, without waiting for a build.

    Non-fresh data is deliberately not returned: dbt commits its models separately.
    """
    with psycopg.connect(**connection_options(), row_factory=dict_row) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            cursor.execute("SELECT * FROM raw.source_sync_status ORDER BY source_id")
            source_sync = cursor.fetchall()
            cursor.execute("SELECT pg_try_advisory_xact_lock_shared(%s) AS acquired", (LOCK_KEY,))
            if not cursor.fetchone()["acquired"]:
                return {"status": {"data_status": "busy"}, "tables": {}, "truncated": [], "source_sync": source_sync}
            cursor.execute("SELECT * FROM marts.mart_pipeline_status")
            status = cursor.fetchone()
            if status is None or status["data_status"] != "fresh":
                return {"status": status or {"data_status": "unknown"}, "tables": {}, "truncated": [], "source_sync": source_sync}
            tables, truncated = {}, []
            for name, query in QUERIES.items():
                cursor.execute(query, (ROW_LIMIT + 1,))
                rows = cursor.fetchall()
                if len(rows) > ROW_LIMIT:
                    truncated.append(name)
                tables[name] = rows[:ROW_LIMIT]
            return {"status": status, "tables": tables, "truncated": truncated, "source_sync": source_sync}
