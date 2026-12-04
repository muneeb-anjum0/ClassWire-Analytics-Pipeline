"""Poll one authorized ClassWire source and preserve changed daily revisions."""
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
import time

import psycopg
from .classwire_import import convert, read_firestore
from .db import connection_options, migrate
from .ingestion import ingest
from .transform import transform


def teaching_dates(snapshot):
    result = {}
    for day, timestamp in snapshot['source_received_at_by_day'].items():
        received = datetime.fromisoformat(timestamp.replace('Z', '+00:00')).date()
        target = ('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday').index(day)
        result[day] = str(received + timedelta(days=(target - received.weekday()) % 7))
    return result


def synchronize(conn, snapshot, project_dir):
    source = 'real-classwire-szabist-isb'
    published = snapshot['last_gmail_checked_at']
    candidate = convert(snapshot, teaching_dates(snapshot), 'szabist-isb', 1, published)
    changed = []
    # Serialize sync workers; ingestion and transformation retain their existing locks.
    conn.execute('SELECT pg_advisory_lock(637829043)')
    try:
        for bulletin in candidate['bulletins']:
            previous = conn.execute('SELECT revision, source_envelope FROM raw.bulletins WHERE source_id=%s AND teaching_date=%s ORDER BY revision DESC LIMIT 1', (source, bulletin['teaching_date'])).fetchone()
            if previous and previous[1]['records'] == bulletin['records']:
                continue
            revision = previous[0] + 1 if previous else 1
            # Convert the full snapshot again with the assigned revision, retaining deterministic IDs.
            updated = convert(snapshot, teaching_dates(snapshot), 'szabist-isb', revision, published)
            changed.append(next(b for b in updated['bulletins'] if b['teaching_date'] == bulletin['teaching_date']))
        if changed:
            from .classwire_import import digest
            candidate['bulletins'] = changed
            candidate['batch_id'] = 'classwire-sync-' + digest(changed)
            ingest(conn, candidate)
        status = conn.execute("SELECT to_regclass('marts.mart_pipeline_status')").fetchone()[0]
        needs_build = not status or conn.execute('SELECT data_status FROM marts.mart_pipeline_status').fetchone()[0] != 'fresh'
        if changed or needs_build:
            _, code = transform(conn, project_dir, Path(sys.executable).with_name('dbt'))
            if code:
                raise RuntimeError('Transformation failed')
        return len(changed)
    finally:
        conn.execute('SELECT pg_advisory_unlock(637829043)')


def main():
    interval = max(30, int(os.environ.get('CLASSWIRE_SYNC_SECONDS', '60')))
    while True:
        try:
            snapshot = read_firestore(os.environ['CLASSWIRE_FIRESTORE_PROJECT'], os.environ['CLASSWIRE_SOURCE_DOCUMENT'])
            with psycopg.connect(**connection_options(), autocommit=True) as conn:
                migrate(conn)
                count = synchronize(conn, snapshot, Path(os.environ.get('CLASSWIRE_DBT_DIR', '/opt/classwire-project/dbt')))
                print(f'ClassWire sync succeeded: {count} changed days.', flush=True)
        except Exception as error:
            print(f'ClassWire sync failed: {type(error).__name__}. Will retry.', flush=True)
        time.sleep(interval)


if __name__ == '__main__':
    main()
