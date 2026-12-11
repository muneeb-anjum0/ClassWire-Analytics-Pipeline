from pathlib import Path
import json
from classwire_analytics.evaluate import run_case,summarize


def test_heldout_baseline_and_gate_injections():
    cases=json.loads((Path(__file__).resolve().parents[1]/'evaluation/heldout.json').read_text())
    baseline=lambda row,candidates,endpoint:{k:v[0] for k,v in candidates.items() if len(v)==1}
    results=[run_case(c,baseline,'fixture') for c in cases]
    assert len({c['id'] for c in cases})==40
    assert summarize(results)['correct_accepted']==20
    assert summarize(results)['unresolved_rows']==16
    assert all(r['correct'] for r in results)
    assert not any(r['called'] for r in results if not r['eligible'])
    injected=[run_case(c,lambda *a:{'room_id':'Invented Room 999'},'fixture') for c in cases if c['eligible']]
    assert all(r['status']=='rejected' and not r['accepted'] for r in injected)
