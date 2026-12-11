from copy import deepcopy
from classwire_analytics.repair import repair, issues

GOOD=dict(course_code='CS101',course_name='Computing',section_code='BSCS3A',faculty_id='Teacher',room_id='101',delivery_mode='in_person',start_time='08:00',end_time='09:00')
class Result:
    def fetchone(self): return None
class Database:
    def execute(self,*args): return Result()
def batch(row,evidence=None):
    return {'bulletins':[{'records':[{'payload':{'cells':row,'source_fields':evidence or {}}}]}]}
def payload(value): return value['bulletins'][0]['records'][0]['payload']
def test_good_rows_never_call_model(monkeypatch):
    monkeypatch.setattr('classwire_analytics.repair.propose',lambda *a: (_ for _ in ()).throw(AssertionError()))
    assert payload(repair(batch(GOOD),'local',Database()))['cells']==GOOD

def test_only_field_specific_source_evidence_is_accepted(monkeypatch):
    row={**GOOD,'course_code':''}
    monkeypatch.setattr('classwire_analytics.repair.propose',lambda *a:{'course_code':'CS101'})
    result=payload(repair(batch(row,{'course':'CS101 Computing'}),'local',Database()))
    assert result['cells']==GOOD and result['original_cells']==row
    assert result['ai_review']['accepted']
    for patch in ({'course_code':'CS999'},{'faculty_id':'Other'},{'course_code':'CS101','room_id':'999'}):
        monkeypatch.setattr('classwire_analytics.repair.propose',lambda *a:patch)
        assert payload(repair(batch(row,{'course':'CS101 Computing'}),'local',Database()))['cells']==row

def test_ambiguous_absent_evidence_and_unavailable_model(monkeypatch):
    row={**GOOD,'course_code':''}
    monkeypatch.setattr('classwire_analytics.repair.propose',lambda *a: (_ for _ in ()).throw(AssertionError()))
    for evidence in ({},{'course':'CS101 / CS102'}):
        assert payload(repair(batch(row,evidence),'local',Database()))['ai_review']['status']=='no_source_evidence'
    monkeypatch.setattr('classwire_analytics.repair.propose',lambda *a: (_ for _ in ()).throw(OSError()))
    assert payload(repair(batch(row,{'course':'CS101'}),'local',Database()))['ai_review']['status']=='unavailable'

def test_strict_quality():
    assert issues(GOOD)==[]
    assert 'invalid_time' in issues({**GOOD,'end_time':'07:00'})
    assert 'missing_faculty_id' in issues({**GOOD,'faculty_id':'TBD'})
    assert 'invalid_course_code' in issues({**GOOD,'course_code':'Computing'})

def test_merged_room_and_teacher_require_supported_joint_patch(monkeypatch):
    row={**GOOD,'room_id':'','faculty_id':'Sana Mukhtar Meeting Room Amin Block'}
    evidence={'faculty':row['faculty_id']}
    patch={'room_id':'Meeting Room Amin Block','faculty_id':'Sana Mukhtar'}
    monkeypatch.setattr('classwire_analytics.repair.propose',lambda *a:patch)
    result=payload(repair(batch(row,evidence),'local',Database()))
    assert result['cells']['faculty_id']=='Sana Mukhtar'
    assert result['cells']['room_id']=='Meeting Room Amin Block'
    patch={'room_id':'Meeting Room Amin Block'}
    assert not payload(repair(batch(row,evidence),'local',Database()))['ai_review']['accepted']
    patch={'faculty_id':'Sana Mukhtar'}
    assert not payload(repair(batch(row,evidence),'local',Database()))['ai_review']['accepted']

def test_teacher_suffix_from_original_course_cell(monkeypatch):
    row={**GOOD,'faculty_id':'TBD'}
    monkeypatch.setattr('classwire_analytics.repair.propose',lambda *a:{'faculty_id':'Nasir shehzad'})
    result=payload(repair(batch(row,{'course':'CSC 1201 Discrete Mathematics (3,0) Nasir shehzad'}),'local',Database()))
    assert result['cells']['faculty_id']=='Nasir shehzad'
    assert result['ai_review']['accepted']

def test_location_alone_is_not_a_faculty_name():
    assert 'missing_faculty_id' in issues({**GOOD,'faculty_id':'FM Radio'})
