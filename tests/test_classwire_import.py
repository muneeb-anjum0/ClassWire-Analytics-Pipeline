import pytest
from classwire_analytics.classwire_import import convert

SNAPSHOT = {"snapshot_version": 1, "items": [{"schedule_day": "Monday", "course_code": "CS101", "course_title": "Computing", "semester_display": "BSCS3A", "faculty": "A Teacher", "room": "ONLINE", "time": "02:00 PM - 03:30 PM"}], "query": "private", "message_ids": ["secret"]}

def test_import_maps_real_rows_and_strips_account_data():
    args = (SNAPSHOT, {"Monday": "2026-12-07"}, "isb", 1, "2026-12-01T00:00:00Z")
    batch = convert(*args)
    assert batch == convert(*args)
    cells = batch["bulletins"][0]["records"][0]["payload"]["cells"]
    assert cells["start_time"] == "14:00"
    assert cells["delivery_mode"] == "online"
    assert cells["faculty_id"] == "A Teacher"
    assert "private" not in str(batch) and "secret" not in str(batch)

def test_wrong_dates_and_missing_days_fail_closed():
    with pytest.raises(ValueError):
        convert(SNAPSHOT, {"Monday": "2026-12-08"}, "isb", 1, "2026-12-01T00:00:00Z")
    with pytest.raises(ValueError):
        convert(SNAPSHOT, {"Tuesday": "2026-12-08"}, "isb", 1, "2026-12-01T00:00:00Z")

def test_invalid_source_intervals_are_retained_for_quality_checks():
    import copy
    snapshot = copy.deepcopy(SNAPSHOT)
    snapshot['items'][0]['time'] = '03:30 PM - 02:00 PM'
    batch = convert(snapshot, {'Monday': '2026-12-07'}, 'isb', 1, '2026-12-01T00:00:00Z')
    cells = batch['bulletins'][0]['records'][0]['payload']['cells']
    assert cells['start_time'] > cells['end_time']


def test_missing_code_requires_unique_same_section_title():
    base = SNAPSHOT["items"][0]
    def codes(*variants):
        snapshot = {**SNAPSHOT, "items":[base, {**base,"course_code":""}, *variants]}
        batch = convert(snapshot, {"Monday":"2026-12-07"}, "isb", 1, "2026-12-01T00:00:00Z")
        return [r["payload"]["cells"]["course_code"] for r in batch["bulletins"][0]["records"]]
    assert codes() == ["CS101", "CS101"]
    assert "" in codes({**base, "course_code":"OTHER"})


def test_compact_meridiem_from_classwire():
    snapshot = {**SNAPSHOT, "items":[{**SNAPSHOT["items"][0], "time":"08:30 PM-09:30PM"}]}
    row = convert(snapshot, {"Monday":"2026-12-07"}, "isb", 1, "2026-12-01T00:00:00Z")["bulletins"][0]["records"][0]
    assert row["payload"]["cells"]["end_time"] == "21:30"
