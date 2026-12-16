"""Exploratory fresh-fixture replication at matched actual history or operation cost."""
import argparse
import hashlib
import json
import platform
import resource
import time
from collections import Counter
from itertools import cycle,islice
from pathlib import Path
from benchmarks.phase10d_matrix import contracts
from benchmarks.phase10d_compare import require_frozen_inputs,measure_history,STRATEGIES,INVALID
from backend.app.experimental.concurrent.scenarios import compile_scenarios
from backend.app.experimental.concurrent.strategies import select_schedules

AMENDMENT_HASH='ed71ce006465c6028fd1f579d92d792cb13fbeed0d5d8744727ef93749d1586a'
MODES={'matched_history':(12,360),'matched_operation':(36,120),'sensitivity':(36,360)}


def run(mode):
    require_frozen_inputs()
    if mode not in MODES:raise ValueError('unsupported comparison mode')
    if hashlib.sha256(Path('benchmarks/PHASE10D_AMENDMENT_V2.md').read_bytes()).hexdigest()!=AMENDMENT_HASH:
        raise ValueError('post-development amendment changed')
    hist_limit,op_limit=MODES[mode];begin=time.perf_counter();rows=[]
    for label,contract in contracts()[:4]:
        scenarios={x.obligation_id.rsplit(':',1)[-1]:x for x in compile_scenarios(contract)}
        for name,fault in (('capacity_competition','split_cap'),('same_refund_retry','split_retry')):
            scenario=scenarios[name]
            if scenario.status!='READY':continue
            for candidate in (None,fault):
                for strategy in STRATEGIES:
                    for seed in ((0,1,2) if strategy=='seeded_random' else (0,)):
                        start=time.perf_counter()
                        original=select_schedules(contract,scenario,strategy,seed=seed,
                                                  max_histories=hist_limit)
                        choices=original if strategy=='seeded_random' else tuple(islice(cycle(original),hist_limit))
                        planning=time.perf_counter()-start
                        histories=[];operations=0
                        for i,choice in enumerate(choices):
                            cost=len(scenario.setup)+3
                            if operations+cost>op_limit:break
                            result=measure_history(contract,scenario,choice,candidate,
                                f'balanced-{mode}-{label}-{candidate or "correct"}-{strategy}-{seed}-{i}')
                            result.pop('history',None)
                            operations+=result['candidate_operations_attempted']
                            histories.append(result)
                        rows.append({'configuration':label,'candidate':candidate or 'correct',
                                     'obligation':name,'strategy':strategy,'seed':seed,
                                     'history_limit':hist_limit,'operation_limit':op_limit,
                                     'planning_seconds':planning,'candidate_operations_attempted':operations,
                                     'histories_executed':len(histories),
                                     'first_invalid_index':next((i for i,x in enumerate(histories) if x['status']==INVALID),None),
                                     'statuses':dict(Counter(x['status'] for x in histories)),
                                     'histories':histories})
    return {'schema_version':1,'mode':mode,'amendment_sha256':AMENDMENT_HASH,
            'rows':rows,'elapsed_seconds':time.perf_counter()-begin,
            'environment':{'python':platform.python_version(),'platform':platform.platform(),
                           'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=MODES,required=True)
    p.add_argument('--output',required=True);a=p.parse_args();path=Path(a.output)
    if path.exists():raise SystemExit('refusing to overwrite existing artifact')
    result=run(a.mode);path.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(path,result['elapsed_seconds'],len(result['rows']))
