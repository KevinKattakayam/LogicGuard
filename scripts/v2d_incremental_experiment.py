"""Frozen V2-D bounded comparison; prints JSON, never overwrites artifacts."""
from __future__ import annotations
import json,statistics,resource
from pathlib import Path
from hashlib import sha256
from backend.app.experimental.incremental_assurance.engine import context,run_revision,semantic_projection,METHODS,valid_record
ROOT=Path(__file__).resolve().parents[1]
PINS={'docs/V2D_FROZEN_PROTOCOL.json':'7a5965968fa610194344a6cc42e9fbdd5042d77b8699b3fbfe79b96fd86fedee',
'docs/V2D_PROTOCOL_AMENDMENT_V1.json':'7ef193725d1ab7265fc5517d280795b03899ed66fe35636b31c57b32de257093',
'docs/V2D_PROTOCOL_AMENDMENT_V2.json':'abff54afc990c6fc316bba3b537cc8e74c53cd8b27cdd4e1f3f8652edcd6b9bf'}
def load():
 for p,h in PINS.items():
  if sha256((ROOT/p).read_bytes()).hexdigest()!=h:raise ValueError('protocol mismatch: '+p)
 return [json.loads((ROOT/p).read_text()) for p in PINS]
def run():
 protocol,_,amend=load();rows=[];evidence=[]
 for case in protocol['case_matrix']:
  prior=run_revision(context(protocol,case,'prior'),'B0_FULL')
  ctx=context(protocol,case,'current');fresh=run_revision(ctx,'B0_FULL')
  expected=amend['case_expectations'][case['id']]
  prior_findings=list(next(iter(prior['histories'].values()))['finding']['payload']['findings'])
  current_findings=list(next(iter(fresh['histories'].values()))['finding']['payload']['findings'])
  for method in METHODS:
   runs=[]
   for _ in range(protocol['repetitions']):
    result=run_revision(ctx,method,prior=None if method=='B0_FULL' else prior,
       trusted_prior_sha256=None if method=='B0_FULL' else prior['integrity_sha256'])
    runs.append(result)
   row={'case_id':case['id'],'partition':case['partition'],'domain':case['domain'],'change_kind':case['change_kind'],
        'method':method,'semantic_agreement':all(semantic_projection(r)==semantic_projection(fresh) for r in runs),
        'record_integrity':all(valid_record(r) for r in runs),'expected_prior_match':prior_findings==expected['prior_findings'],
        'expected_current_match':current_findings==expected['current_findings'],
        'prior_findings':prior_findings,'current_findings':current_findings,
        'current_all_findings':{w:h['finding']['payload']['findings'] for w,h in fresh['histories'].items()},
        'coverage':fresh['coverage'],'unresolved':fresh['unresolved'],
        'times_seconds':[r['elapsed_seconds'] for r in runs],
        'median_seconds':statistics.median(r['elapsed_seconds'] for r in runs),
        'range_seconds':[min(r['elapsed_seconds'] for r in runs),max(r['elapsed_seconds'] for r in runs)],
        'counters':[r['counters'] for r in runs], 'decisions':runs[0]['decisions']}
   rows.append(row)
   if method=='PROPOSED_TYPED':evidence.append({'case_id':case['id'],'prior':prior,'current':runs[0],'fresh_semantic_sha256':sha256(json.dumps(semantic_projection(fresh),sort_keys=True,separators=(',',':')).encode()).hexdigest()})
 return {'schema_version':1,'scope':'UNSIGNED_V2D_EXPERIMENT','parent_commit':'0656da760f875eba9144e8741513a889e326ced8',
  'protocol_hashes':PINS,'case_count':len(protocol['case_matrix']),'method_count':len(METHODS),'repetitions':protocol['repetitions'],
  'rows':rows,'representative_evidence':evidence,'peak_rss_bytes_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
  'limitations':['same-author synthetic cases','B0 shares semantic evaluators with incremental methods','conditional on declared source manifest and deterministic local execution']}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
