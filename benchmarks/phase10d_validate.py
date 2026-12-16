"""Independent arithmetic checks on retained Phase 10D comparison artifacts."""
import json
from collections import defaultdict
from pathlib import Path
from benchmarks.phase10d_compare import require_frozen_inputs,INVALID,VALID


def validate(path):
    payload=json.loads(Path(path).read_text())
    rows=payload.get('concurrent',payload.get('rows'))
    if not isinstance(rows,list) or not rows:raise ValueError('missing comparison rows')
    histories=0;operations=0;disagreements=0;errors=0
    for row in rows:
        entries=row['histories']
        if len(entries)!=row.get('executed_histories',row.get('histories_executed')):
            raise ValueError('history count differs')
        actual=sum(x['candidate_operations_attempted'] for x in entries)
        if actual!=row['candidate_operations_attempted']:
            raise ValueError('candidate operation accounting differs')
        if actual>row.get('operation_ceiling',row.get('operation_limit')):
            raise ValueError('candidate operation bound exceeded')
        if len(entries)>row.get('history_ceiling',row.get('history_limit')):
            raise ValueError('history bound exceeded')
        for item in entries:
            if item['status']!=item['independent_status']:disagreements+=1
            if item['status'] not in (VALID,INVALID):errors+=1
            if row['candidate']=='correct' and item['status']!=VALID:
                raise ValueError('correct control did not conform')
        for replay in row.get('replay',[]):
            if replay['status']!='CONFIRMED':raise ValueError('detected fault replay not confirmed')
        histories+=len(entries);operations+=actual
    if disagreements:raise ValueError(f'{disagreements} checker disagreements')
    if errors:raise ValueError(f'{errors} unresolved/incomplete/execution error histories')
    if 'sequential_ctdws' in payload:
        if any(x['discrepancy_plans'] or x['statuses']!={'COMPLETE':x['plans']}
               for x in payload['sequential_ctdws']):
            raise ValueError('sequential adapter nonconformity')
    if payload.get('mode') in ('matched_history','matched_operation','sensitivity'):
        paired=defaultdict(set)
        for row in rows:
            key=(row['configuration'],row['candidate'],row['obligation'])
            paired[key].add((row['candidate_operations_attempted'],row['histories_executed']))
        if any(len(values)!=1 for values in paired.values()):
            raise ValueError('paired methods consumed different work')
    return {'file':str(path),'rows':len(rows),'histories':histories,
            'candidate_operations':operations,'checker_disagreements':disagreements,
            'unresolved_or_errors':errors}


if __name__=='__main__':
    require_frozen_inputs()
    for name in ('phase10d_development_corrected','phase10d_heldout_matched',
                 'phase10d_balanced_history','phase10d_balanced_operations',
                 'phase10d_balanced_sensitivity'):
        path=Path('benchmarks/raw')/(name+'.json')
        if path.exists():print(json.dumps(validate(path),sort_keys=True))
