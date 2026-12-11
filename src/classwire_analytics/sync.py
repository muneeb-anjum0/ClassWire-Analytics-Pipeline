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
            from .repair import POLICY
            retry = previous and any(r['payload'].get('ai_review', {}).get('status') == 'unavailable' or r['payload'].get('ai_review', {}).get('policy', POLICY) != POLICY for r in previous[1]['records'])
            if previous and previous[1].get('input_records') == bulletin['records'] and not retry:
                continue
            revision = previous[0] + 1 if previous else 1
            from copy import deepcopy
            from .classwire_import import digest
            updated = deepcopy(bulletin)
            updated['input_records'] = deepcopy(bulletin['records'])
            updated['revision'] = revision
            from .repair import repair
            repair({'bulletins':[updated]}, os.getenv('CLASSWIRE_AI_ENDPOINT'), conn)
            if previous and previous[1]['records'] == updated['records']:
                continue
            updated['bulletin_id'] = 'classwire-' + digest(updated)
            changed.append(updated)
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


def refresh():
    source = 'real-classwire-szabist-isb'
    with psycopg.connect(**connection_options(), autocommit=True) as conn:
        migrate(conn)
        conn.execute("""INSERT INTO raw.source_sync_status(source_id,last_attempt_at,status)
            VALUES (%s,now(),'running') ON CONFLICT(source_id) DO UPDATE
            SET last_attempt_at=now(),status='running',error_code=NULL""", (source,))
        try:
            snapshot = read_firestore(os.environ['CLASSWIRE_FIRESTORE_PROJECT'], os.environ['CLASSWIRE_SOURCE_DOCUMENT'])
            count = synchronize(conn, snapshot, Path(os.environ.get('CLASSWIRE_DBT_DIR', '/opt/classwire-project/dbt')))
            conn.execute("""UPDATE raw.source_sync_status SET status='succeeded',last_success_at=now(),
                source_checked_at=%s,error_code=NULL,consecutive_failures=0 WHERE source_id=%s""",
                (snapshot.get('last_gmail_checked_at'), source))
        except Exception as error:
            conn.execute("""UPDATE raw.source_sync_status SET status='failed',error_code=%s,
                consecutive_failures=consecutive_failures+1 WHERE source_id=%s""", (type(error).__name__,source))
            raise
    print(f'ClassWire sync succeeded: {count} changed days.', flush=True)
    return {"changed_days": count, "checked_at": datetime.now(timezone.utc).isoformat()}


def main():
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/refresh":
                self.send_error(404)
                return
            try:
                body = json.dumps(refresh()).encode()
            except Exception as error:
                print(f'ClassWire refresh failed: {type(error).__name__}', flush=True)
                self.send_error(503)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

    interval = max(30, int(os.environ.get("CLASSWIRE_SYNC_SECONDS", "60")))
    with HTTPServer(("0.0.0.0", 8090), Handler) as server:
        due = time.monotonic()
        while True:
            if time.monotonic() >= due:
                try:
                    refresh()
                except Exception as error:
                    print(f'ClassWire sync failed: {type(error).__name__}. Will retry.', flush=True)
                due = time.monotonic() + interval
            server.timeout = max(0, due - time.monotonic())
            server.handle_request()


if __name__ == "__main__":
    main()
