import copy
from datetime import date
import os
from pathlib import Path
import psycopg
import pytest
from classwire_analytics.sync import synchronize, teaching_dates
from classwire_analytics.db import connection_options, migrate

SNAPSHOT = {'snapshot_version':1, 'last_gmail_checked_at':'2026-12-03T09:00:00Z',
 'source_received_at_by_day':{'Monday':'2026-11-29T08:00:00Z'},
 'items':[{'schedule_day':'Monday','course_code':'CS101','course_title':'Computing',
 'semester_display':'BSCS3A','faculty':'Teacher','room':'101','time':'02:00 PM - 03:00 PM'}]}

def test_receipt_weekday_policy_matches_confirmed_dates():
 assert teaching_dates(SNAPSHOT) == {'Monday':'2026-11-30'}

@pytest.mark.integration
@pytest.mark.skipif(os.getenv('CLASSWIRE_TEST_DATABASE') != '1', reason='dedicated database required')
def test_changed_day_revision_unchanged_replay_and_bad_row_quarantine():
 with psycopg.connect(**connection_options(), autocommit=True) as conn:
  migrate(conn)
  project = Path(__file__).resolve().parents[1] / 'dbt'
  assert synchronize(conn,SNAPSHOT,project) == 1
  assert synchronize(conn,SNAPSHOT,project) == 0
  updated=copy.deepcopy(SNAPSHOT)
  updated['items'][0]['room']='102'
  updated['items'].append({**updated['items'][0], 'course_code':'', 'course_title':'Missing code', 'time':'04:00 PM - 05:00 PM'})
  assert synchronize(conn,updated,project) == 1
  assert conn.execute("select count(*) from raw.bulletins where source_id='real-classwire-szabist-isb'").fetchone()[0] == 2
  assert conn.execute("select count(*) from marts.fct_class_occurrences where source_id='real-classwire-szabist-isb'").fetchone()[0] == 1
  assert conn.execute("select count(*) from marts.mart_quality_issues where issue_code='missing_course_code'").fetchone()[0] >= 1
