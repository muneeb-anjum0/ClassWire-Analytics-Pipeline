import os
from datetime import datetime, timezone, timedelta
import psycopg
import pytest
from classwire_analytics.db import connection_options, migrate

@pytest.mark.integration
@pytest.mark.skipif(os.getenv('CLASSWIRE_TEST_DATABASE')!='1',reason='dedicated database required')
def test_refresh_failure_persists_and_recovery_clears_error(monkeypatch):
    from classwire_analytics import sync
    monkeypatch.setenv('CLASSWIRE_FIRESTORE_PROJECT','fixture')
    monkeypatch.setenv('CLASSWIRE_SOURCE_DOCUMENT','fixture')
    monkeypatch.setattr(sync,'read_firestore',lambda *a:{'last_gmail_checked_at':'2026-12-01T10:00:00Z'})
    monkeypatch.setattr(sync,'synchronize',lambda *a:0)
    sync.refresh()
    with psycopg.connect(**connection_options(),autocommit=True) as conn:
        first=conn.execute('select last_success_at from raw.source_sync_status').fetchone()[0]
    def fail(*args): raise OSError('secret connection details')
    monkeypatch.setattr(sync,'read_firestore',fail)
    with pytest.raises(OSError): sync.refresh()
    with psycopg.connect(**connection_options(),autocommit=True) as conn:
        row=conn.execute('select status,error_code,last_success_at,consecutive_failures from raw.source_sync_status').fetchone()
        assert row==('failed','OSError',first,1)
    monkeypatch.setattr(sync,'read_firestore',lambda *a:{'last_gmail_checked_at':'2026-12-01T10:00:00Z'})
    sync.refresh()
    with psycopg.connect(**connection_options(),autocommit=True) as conn:
        row=conn.execute('select status,error_code,consecutive_failures from raw.source_sync_status').fetchone()
        assert row==('succeeded',None,0)


def test_dashboard_distinguishes_source_failure_from_successful_build(monkeypatch):
    from streamlit.testing.v1 import AppTest
    from pathlib import Path
    now=datetime.now(timezone.utc)
    data={'status':{'data_status':'fresh'},'truncated':[], 'tables':{name:[] for name in ('classes','courses','rooms','conflicts','quality')},
          'source_sync':[{'source_id':'real-classwire-szabist-isb','last_attempt_at':now,'last_success_at':now-timedelta(hours=1),'source_checked_at':now-timedelta(days=1),'status':'failed','error_code':'OSError'}]}
    monkeypatch.setattr('classwire_analytics.dashboard_data.load_snapshot',lambda:data)
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'dashboard/app.py')).run()
    assert not app.exception
    assert any('Source sync failed' in v.value and 'Last successful source sync' in v.value for v in app.warning)
    data['source_sync'][0].update(status='succeeded',last_attempt_at=now-timedelta(minutes=5))
    app.run()
    assert any('not checked in' in v.value for v in app.warning)
