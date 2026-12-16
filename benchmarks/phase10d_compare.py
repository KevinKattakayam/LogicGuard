"""Exploratory, budget-bounded Phase 10D comparison over the frozen witness pool."""
import argparse
import hashlib
import json
import platform
import resource
import time
from collections import Counter
from pathlib import Path

from benchmarks.phase10d_matrix import contracts, matrix
from backend.app.experimental.concurrent.scenarios import compile_scenarios
from backend.app.experimental.concurrent.strategies import select_schedules
from backend.app.experimental.concurrent.execute import execute_scenario
from backend.app.experimental.concurrent.checker import check_history
from backend.app.experimental.concurrent.independent import enumerate_short_history
from backend.app.experimental.concurrent.replay_v2 import replay_scenario
from backend.app.experimental.concurrent.sequential_adapter import execute_ctdws

VALID='VALID_EXPLANATION_FOUND'
INVALID='NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'
STRATEGIES=('seeded_random','bounded_exhaustive','contract_directed','contract_directed_no_priority')
EXPECTED_PROTOCOL='78aebb7624ac64da32e7f0b7400a724c67ba16171f287669bd7ff13894768a7b'
EXPECTED_MATRIX='40f8371b13144ad74759122a3c01a3501b380cb2316218f25bf649583c3c9b8f'


def _hash(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require_frozen_inputs():
    if _hash('benchmarks/PHASE10D_PROTOCOL.md')!=EXPECTED_PROTOCOL:
        raise ValueError('frozen protocol changed')
    if _hash('benchmarks/raw/phase10d_applicability.json')!=EXPECTED_MATRIX:
        raise ValueError('pre-outcome applicability matrix changed')
    if json.loads(Path('benchmarks/raw/phase10d_applicability.json').read_text())!=matrix():
        raise ValueError('applicability matrix no longer matches compiler')


def observed_identity(h):
    return (tuple(sorted((x.operation.operation_id,x.completion.local.accepted,
        x.completion.local.reason) for x in h.operations)),
        h.final_state.observation.ledger,h.final_state.observation.active_policy)


def measure_history(contract,scenario,choice,fault,run_id):
    start=time.perf_counter()
    try:
        h=execute_scenario(contract,scenario,fault=fault,overlap=choice.overlap,
                           reverse=choice.reverse,run_id=run_id)
    except Exception as exc:
        return {'status':'EXECUTION_ERROR','error':type(exc).__name__,
                'candidate_seconds':time.perf_counter()-start,'candidate_operations_attempted':len(scenario.setup)+3}
    execution=time.perf_counter()-start
    start=time.perf_counter();result=check_history(contract,h,max_states=1000)
    checking=time.perf_counter()-start
    independent=enumerate_short_history(contract,h,max_orders=24)
    events=tuple((x.operation.operation_id,x.invocation.event_index,x.completion.event_index,
                  x.completion.local.accepted if x.completion.local else None,
                  x.completion.local.reason if x.completion.local else None) for x in h.operations)
    return {'status':result.status,'independent_status':independent.status,
            'history':h,'history_id':h.history_id,'events':events,
            'overlap_requested':choice.overlap,
            'overlap_observed':max(x.invocation.event_index for x in h.operations)<min(x.completion.event_index for x in h.operations),
            'candidate_seconds':execution,'checking_seconds':checking,
            'candidate_operations_attempted':len(scenario.setup)+3,
            'setup_operations':len(scenario.setup),'probe_operations':2,'observation_operations':1,
            'states_explored':result.states_explored,'complete_orders':result.complete_orders_considered,
            'ledger':h.final_state.observation.ledger,'explanation':result.explanation}


def compare_pair(contract,label,scenario,fault,strategy,seed,history_budget,operation_budget,replay):
    begin=time.perf_counter()
    choices=select_schedules(contract,scenario,strategy,seed=seed,max_histories=history_budget)
    planning=time.perf_counter()-begin
    rows=[];replay_rows=[];operations=0;first_invalid=None
    for i,choice in enumerate(choices):
        cost=len(scenario.setup)+3
        if operations+cost>operation_budget:break
        result=measure_history(contract,scenario,choice,fault,f'{label}-{fault or "correct"}-{strategy}-{seed}-{i}')
        operations+=result['candidate_operations_attempted']
        h=result.pop('history',None)
        if result['status']==INVALID and first_invalid is None and h is not None:
            first_invalid=h
        rows.append(result)
    if replay and first_invalid is not None:
        start=time.perf_counter();r=replay_scenario(contract,scenario,first_invalid,fault=fault,repetitions=2)
        replay_rows.append({'status':r.status,'history_id':first_invalid.history_id,
                            'seconds':time.perf_counter()-start,
                            'candidate_operations_attempted':2*(len(scenario.setup)+3),
                            'original_history':first_invalid.model_dump(mode='json')})
    return {'configuration':label,'contract_hash':contract.authority_hash(),
            'obligation':scenario.obligation_id.rsplit(':',1)[-1],
            'candidate':fault or 'correct','strategy':strategy,'seed':seed,
            'history_ceiling':history_budget,'operation_ceiling':operation_budget,
            'planning_seconds':planning,'candidate_operations_attempted':operations,
            'executed_histories':len(rows),'statuses':dict(Counter(x['status'] for x in rows)),
            'histories':rows,'replay':replay_rows,'wall_seconds':time.perf_counter()-begin}


def run(*,partition='development',history_budget=12,operation_budget=120,replay=True):
    require_frozen_inputs()
    if partition not in ('development','heldout','all') or not 1<=history_budget<=36 or not 1<=operation_budget<=360:
        raise ValueError('outside declared bounded protocol')
    begin=time.perf_counter();rows=[];sequential=[]
    for label,contract in contracts():
        if partition!='all' and not label.startswith(partition+'_'):continue
        scenarios={x.obligation_id.rsplit(':',1)[-1]:x for x in compile_scenarios(contract)}
        for fault in (None,'split_cap','split_retry'):
            seq=execute_ctdws(contract,fault=fault,trace_budget=history_budget,operation_budget=operation_budget)
            sequential.append({'configuration':label,'candidate':fault or 'correct','plans':len(seq),
                               'operations':sum(x.operations for x in seq),
                               'statuses':dict(Counter(x.status for x in seq)),
                               'discrepancy_plans':sum(bool(x.discrepancies) for x in seq),
                               'seconds':sum(x.seconds for x in seq),
                               'details':[x.__dict__ for x in seq]})
        for name,fault in (('capacity_competition','split_cap'),('same_refund_retry','split_retry')):
            scenario=scenarios[name]
            if scenario.status!='READY':continue
            for candidate in (None,fault):
                for strategy in STRATEGIES:
                    for seed in ((0,1,2) if strategy=='seeded_random' else (0,)):
                        rows.append(compare_pair(contract,label,scenario,candidate,strategy,seed,
                            history_budget,operation_budget,replay and candidate is not None))
    return {'schema_version':1,'phase':'10D exploratory comparative study',
            'partition':partition,'protocol_sha256':EXPECTED_PROTOCOL,'matrix_sha256':EXPECTED_MATRIX,
            'history_ceiling':history_budget,'operation_ceiling':operation_budget,
            'sequential_ctdws':sequential,'concurrent':rows,
            'elapsed_seconds':time.perf_counter()-begin,
            'environment':{'python':platform.python_version(),'platform':platform.platform(),
                           'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--partition',choices=('development','heldout','all'),default='development')
    parser.add_argument('--history-budget',type=int,default=12);parser.add_argument('--operation-budget',type=int,default=120)
    parser.add_argument('--output',required=True);args=parser.parse_args()
    result=run(partition=args.partition,history_budget=args.history_budget,operation_budget=args.operation_budget)
    path=Path(args.output)
    if path.exists():raise SystemExit('refusing to overwrite existing artifact')
    path.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(path, result['elapsed_seconds'],len(result['concurrent']),len(result['sequential_ctdws']))
