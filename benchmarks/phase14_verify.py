"""Inspection-only local re-execution of the retained finite experiment."""
import json
from pathlib import Path
from hashlib import sha256
from backend.app.experimental.multi_policy.models import PolicyHistorySpec,PolicyHistory,TemporalRun
from backend.app.experimental.multi_policy.runner import run,verify_local_record,candidate_identity
from backend.app.experimental.multi_policy.scenarios import POOL
from backend.app.experimental.multi_policy.target import MODES
from benchmarks.phase14_evaluate import PROTOCOL_SHA,select


def verify(path='benchmarks/raw/phase14_multiversion_initial.json'):
    raw=Path(path).read_bytes();data=json.loads(raw)
    if sha256(Path('benchmarks/PHASE14_PROTOCOL.md').read_bytes()).hexdigest()!=PROTOCOL_SHA or \
       data['protocol_sha256']!=PROTOCOL_SHA or data['signed_release_authority'] is not False:
        raise ValueError('protocol or release-authority mismatch')
    contexts={c['configuration']:c for c in data['contexts']}
    if set(contexts)!={'A','B'} or len(data['rows'])!=120:
        raise ValueError('incomplete frozen matrix')
    methods=(('fixed',None),('exhaustive',None),('random',7),('random',19),('directed',None))
    expected_matrix={(config,mode,ceiling,method,seed) for config in ('A','B')
        for mode in MODES for ceiling in ('primary','sensitivity') for method,seed in methods}
    actual_matrix=[(r['configuration'],r['mode'],r['ceiling'],r['method'],r['seed'])
                   for r in data['rows']]
    if len(set(actual_matrix))!=120 or set(actual_matrix)!=expected_matrix:
        raise ValueError('frozen evaluation matrix mismatch')
    checked=0
    for row in data['rows']:
        context=contexts[row['configuration']]
        spec=PolicyHistorySpec.model_validate_json(json.dumps(context['spec']))
        if set(context['histories'])!=set(POOL):
            raise ValueError('frozen history pool mismatch')
        if context['spec_hash']!=spec.content_hash() or \
           row['candidate_identity']!=candidate_identity(spec,row['mode']) or \
           tuple(row['selected'])!=select(row['method'],row['seed']):
            raise ValueError('context, candidate or selection mismatch')
        limit=(4,30) if row['ceiling']=='primary' else (8,60)
        if len(row['executed'])>limit[0] or row['candidate_operations']>limit[1]:
            raise ValueError('budget exceeded')
        remaining=limit[1];scheduled=[];skipped=[]
        for name in row['selected']:
            history=PolicyHistory.model_validate_json(json.dumps(context['histories'][name]))
            if history.spec_hash!=spec.content_hash() or history.fixture_id!=spec.fixture_id:
                raise ValueError('history specification identity mismatch')
            if len(scheduled)>=limit[0]:
                skipped.append({'history':name,'reason':'TRACE_BUDGET'})
            elif len(history.steps)>remaining:
                skipped.append({'history':name,'reason':'OPERATION_BUDGET'})
            else:
                remaining-=len(history.steps);scheduled.append(name)
        if [e['history'] for e in row['executed']]!=scheduled or row['skipped']!=skipped:
            raise ValueError('schedule or budget evidence mismatch')
        for entry in row['executed']:
            history=PolicyHistory.model_validate_json(json.dumps(context['histories'][entry['history']]))
            fresh=run(spec,history,row['mode'])
            for key,value in (('history_hash',history.content_hash()),
                              ('status',fresh.status),('first_discrepancy',fresh.first_discrepancy),
                              ('candidate_steps',fresh.candidate_steps),
                              ('reference_steps',fresh.reference_steps),
                              ('replay_steps',fresh.replay_steps)):
                if entry[key]!=value:raise ValueError('history execution evidence mismatch: '+key)
            checked+=1
        if row['candidate_operations']!=sum(e['candidate_steps'] for e in row['executed']) or \
           row['reference_operations']!=sum(e['reference_steps'] for e in row['executed']) or \
           row['replay_operations']!=sum(e['replay_steps'] for e in row['executed']) or \
           row['unresolved_executions']!=sum(e['status']=='UNRESOLVED' for e in row['executed']):
            raise ValueError('operation accounting mismatch')
        first=next((e for e in row['executed'] if e['status']=='DISCREPANCY'),None)
        if (row['detected'] is None)!=(first is None) or \
           (first is not None and (row['detected']['history']!=first['history'] or
            row['detected']['operations_to_first']!=sum(e['candidate_steps'] for e in
                row['executed'][:row['executed'].index(first)+1]))):
            raise ValueError('first discrepancy evidence mismatch')
        if row['detected']:
            name=row['detected']['history']
            history=PolicyHistory.model_validate_json(json.dumps(context['histories'][name]))
            record=TemporalRun.model_validate_json(json.dumps(row['detected']['record']))
            if name not in [e['history'] for e in row['executed']] or record.status!='DISCREPANCY':
                raise ValueError('missing detected history')
            verify_local_record(spec,history,record)
    return {'artifact_sha256':sha256(raw).hexdigest(),'rows':len(data['rows']),
            'reexecuted_histories':checked,'experimental_only':True}

if __name__=='__main__':print(json.dumps(verify(),sort_keys=True))
