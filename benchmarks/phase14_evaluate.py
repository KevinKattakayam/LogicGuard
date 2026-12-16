"""Offline, hash-pinned finite Phase 14 comparison. Run from repository root."""
from hashlib import sha256
import json
from pathlib import Path
import random
import resource
from time import perf_counter
from backend.app.experimental.multi_policy.scenarios import CONFIGS,POOL,make_spec,plans
from backend.app.experimental.multi_policy.target import MODES
from backend.app.experimental.multi_policy.runner import run,verify_local_record,candidate_identity

PROTOCOL_SHA='e39128d394a85235498fb6b6a7151c9b9a11b94836aa231c8f73e7bdb5ec99d6'
ORDERED=('rollback_cap','rollback_retry','rollback_pending','rollback_provenance',
         'three_then_rollback','three_chain','two_pending','two_retry')
FIXED=('two_pending','three_chain','rollback_pending','rollback_retry')


def select(name,seed=None):
    if name=='fixed':return FIXED
    if name=='exhaustive':return POOL
    if name=='directed':return ORDERED
    if name=='random' and seed in (7,19):
        result=list(POOL);random.Random(seed).shuffle(result);return tuple(result)
    raise ValueError('selector outside frozen protocol')


def evaluate():
    if sha256(Path('benchmarks/PHASE14_PROTOCOL.md').read_bytes()).hexdigest()!=PROTOCOL_SHA:
        raise ValueError('frozen protocol was changed')
    start=perf_counter();rows=[];contexts=[]
    methods=(('fixed',None),('exhaustive',None),('random',7),('random',19),('directed',None))
    for config in CONFIGS:
        spec=make_spec(config);pool=plans(spec)
        contexts.append({'configuration':config,'spec':spec.model_dump(mode='json'),
            'spec_hash':spec.content_hash(),
            'histories':{n:h.model_dump(mode='json') for n,h in pool.items()}})
        for mode in MODES:
            for ceiling,traces,operations in (('primary',4,30),('sensitivity',8,60)):
                for method,seed in methods:
                    selected_at=perf_counter();names=select(method,seed)
                    planning_seconds=perf_counter()-selected_at
                    remaining=operations;seen=[];skipped=[];detected=None
                    for name in names:
                        history=pool[name]
                        if len(seen)>=traces:
                            skipped.append({'history':name,'reason':'TRACE_BUDGET'});continue
                        if len(history.steps)>remaining:
                            skipped.append({'history':name,'reason':'OPERATION_BUDGET'});continue
                        remaining-=len(history.steps)
                        result=run(spec,history,mode)
                        verify_local_record(spec,history,result)
                        seen.append({'history':name,'history_hash':history.content_hash(),
                            'status':result.status,'first_discrepancy':result.first_discrepancy,
                            'candidate_steps':result.candidate_steps,
                            'reference_steps':result.reference_steps,
                            'replay_steps':result.replay_steps,'seconds':result.seconds,
                            'unresolved_reason':result.unresolved_reason})
                        if result.status=='DISCREPANCY' and detected is None:
                            detected={'history':name,'record':result.model_dump(mode='json'),
                                'operations_to_first':sum(x['candidate_steps'] for x in seen)}
                    rows.append({'configuration':config,'mode':mode,'candidate_identity':candidate_identity(spec,mode),
                        'ceiling':ceiling,'method':method,'seed':seed,'selected':names,
                        'executed':seen,'skipped':skipped,'detected':detected,
                        'candidate_operations':sum(x['candidate_steps'] for x in seen),
                        'reference_operations':sum(x['reference_steps'] for x in seen),
                        'replay_operations':sum(x['replay_steps'] for x in seen),
                        'planning_seconds':planning_seconds,
                        'execution_seconds':sum(x['seconds'] for x in seen),
                        'unresolved_executions':sum(x['status']=='UNRESOLVED' for x in seen)})
    return {'schema_version':1,'experimental_scope':'MULTI_POLICY_HISTORY_EXPERIMENT_V1',
        'signed_release_authority':False,'protocol_sha256':PROTOCOL_SHA,
        'contexts':contexts,'rows':rows,'elapsed_seconds':perf_counter()-start,
        'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}

if __name__=='__main__':print(json.dumps(evaluate(),indent=2,sort_keys=True))
