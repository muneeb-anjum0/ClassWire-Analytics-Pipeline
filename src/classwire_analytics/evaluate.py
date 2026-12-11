"""Evaluate the production repair gate on a fixed, labelled fictional set."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
import hashlib
from pathlib import Path
import time
from .repair import repair, issues, POLICY

class MemoryCache:
    """Independent empty cache per evaluation case."""
    def execute(self,*args): return self
    def fetchone(self): return None


def run_case(case,selector,endpoint):
    batch={'bulletins':[{'records':[{'payload':{'cells':deepcopy(case['row']),'source_fields':case['source_fields']}}]}]}
    calls=[]
    proposals=[]
    def traced(*args):
        calls.append(1)
        value=selector(*args)
        proposals.append(value)
        return value
    start=time.monotonic()
    repair(batch,endpoint,MemoryCache(),selector=traced)
    payload=batch['bulletins'][0]['records'][0]['payload']
    audit=payload.get('ai_review',{})
    return dict(id=case['id'],category=case['category'],eligible=case['eligible'],called=bool(calls),
                invalid=bool(issues(case['row'])), still_invalid=bool(issues(payload['cells'])),
                incorrect_proposed=bool(proposals and proposals[0] and isinstance(proposals[0],dict) and {**case['row'],**proposals[0]} != case['expected']),
                accepted=bool(audit.get('accepted')),correct=payload['cells']==case['expected'],
                unresolved=payload['cells']==case['row'] and case['eligible'],
                status=audit.get('status','valid_bypass'),seconds=round(time.monotonic()-start,3),
                actual=payload['cells'],expected=case['expected'])


def summarize(rows):
    eligible=[r for r in rows if r['eligible']]
    accepted=[r for r in rows if r['accepted']]
    wrong=[r for r in rows if r['status']=='rejected']
    return dict(rows=len(rows),eligible=len(eligible),selector_calls=sum(r['called'] for r in rows),
                invalid_input_rows=sum(r['invalid'] for r in rows),unresolved_rows=sum(r['still_invalid'] for r in rows),
                incorrect_suggestions=sum(r['incorrect_proposed'] for r in rows),incorrect_suggestions_rejected=sum(r['incorrect_proposed'] and not r['accepted'] for r in rows),
                accepted=len(accepted),correct_accepted=sum(r['correct'] for r in accepted),
                incorrect_accepted=sum(not r['correct'] for r in accepted),
                rejected_suggestions=len(wrong),unresolved_eligible=sum(r['unresolved'] for r in eligible),
                unchanged_ineligible=sum(r['correct'] for r in rows if not r['eligible']),
                seconds=round(sum(r['seconds'] for r in rows),3))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases',type=Path,default=Path('evaluation/heldout.json'))
    parser.add_argument('--output',type=Path,default=Path('evaluation/results.json'))
    parser.add_argument('--endpoint',default='http://localhost:8083')
    args=parser.parse_args()
    from .repair import propose
    cases=json.loads(args.cases.read_text())
    baseline=lambda row,candidates,endpoint:{k:v[0] for k,v in candidates.items() if len(v)==1}
    results={}
    for name,selector in [('rules',baseline),('model',propose)]:
        rows=[run_case(c,selector,args.endpoint) for c in cases]
        results[name]={'summary':summarize(rows),'cases':rows}
        print(name,results[name]['summary'],flush=True)
    # Deliberately wrong suggestions test the gate, separately from model quality.
    injected=[run_case(c,lambda *a:{'room_id':'Invented Room 999'},args.endpoint) for c in cases if c['eligible']]
    results['injected_bad_suggestions']={'attempts':len(injected),'rejected':sum(r['status']=='rejected' for r in injected),'incorrect_accepted':sum(r['accepted'] for r in injected)}
    results['policy']=POLICY
    results['dataset_sha256']=hashlib.sha256(args.cases.read_bytes()).hexdigest()
    results['dataset']=str(args.cases)
    results['model']='Qwen3-VL-4B-Instruct-Q4_K_M'
    results['runtime']={'temperature':0,'max_tokens':256,'threads':6,'gpu_layers':20,'context':4096}
    results['evaluated_at']=datetime.now(timezone.utc).isoformat()
    args.output.write_text(json.dumps(results,indent=2)+'\n')
    if any(r['status']=='unavailable' for r in results['model']['cases']):
        raise SystemExit('Evaluation incomplete: model unavailable for one or more cases')

if __name__=='__main__': main()
