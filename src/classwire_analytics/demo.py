"""A credential-free, repeatable walkthrough using fictional timetables."""
from datetime import date
import json
from pathlib import Path
import sys
import psycopg
from .db import connection_options, migrate
from .workflow import synthetic_batch
from .ingestion import ingest
from .transform import transform


def main():
    batch = synthetic_batch(date(2026, 12, 7))
    with psycopg.connect(**connection_options(), autocommit=True) as conn:
        migrate(conn)
        print('1. SYNTHETIC INPUT', json.dumps(batch['bulletins'][0]['records'][0]), flush=True)
        print('2. INGEST', json.dumps(ingest(conn,batch)), flush=True)
        row = conn.execute('SELECT payload FROM raw.bulletin_rows WHERE bulletin_id=%s AND row_id=%s',(batch['bulletins'][0]['bulletin_id'],batch['bulletins'][0]['records'][0]['row_id'])).fetchone()
        print('3. RAW POSTGRESQL RECORD', json.dumps(row[0]), flush=True)
        print('4. DBT transforms raw -> staging -> current revisions -> marts', flush=True)
        _, code = transform(conn,Path('/app/dbt'),Path(sys.executable).with_name('dbt'))
        if code: raise RuntimeError('Demo transformation failed')
        print('5. QUALITY FINDINGS', conn.execute('SELECT issue_code,count(*) FROM marts.mart_quality_issues GROUP BY 1 ORDER BY 1').fetchall(), flush=True)
        print('6. PUBLISHED MEETINGS', conn.execute('SELECT count(*) FROM marts.fct_class_occurrences').fetchone()[0], flush=True)
        print('7. REPLAY',json.dumps(ingest(conn,batch)),flush=True)
        print('8. REVISIONS',conn.execute('SELECT teaching_date,revision FROM raw.bulletins ORDER BY teaching_date,revision').fetchall(),flush=True)
    print('Dashboard ready at http://localhost:8502',flush=True)

if __name__=='__main__':
    main()
