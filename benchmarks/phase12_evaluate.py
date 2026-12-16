"""Bounded offline Phase 12 comparison; emits JSON, never calls a provider."""
from hashlib import sha256
import json
import random
import resource
from pathlib import Path
from time import perf_counter
from backend.app.contracts.models import TransitionContract
from backend.app.planner.synthesis import synthesize
from backend.app.verification.baselines import all_interior_cuts
from backend.app.verification.engine import execute as native_execute
from backend.app.experimental.external_adapter.adapter import AdapterConfig,InProcessClient,LocalRestAdapter
from backend.app.experimental.external_adapter.target import create_app,FAULTS
from backend.app.experimental.external_adapter.runner import run_plan,replay

PROTOCOL_HASH='ca3cb6c17001eb5b01f9303820e3fb7344123e225e25b8570d2842f77047bf82'
FAULT_ORDER=('correct','stale_pending','duplicate_retry','aggregate_bypass','reopen_rejected')
FIXED_NAMES=('pending','prior_approval','retry','rejected','aggregate')
TRACE_BUDGET=16
OPERATION_BUDGET=60

def _hash(path):return sha256(Path(path).read_bytes()).hexdigest()

def select(contract):
    directed=synthesize(contract)
    all_cuts=tuple(cut for plan in directed for cut in all_interior_cuts(contract,plan))
    fixed=tuple(next(p for p in directed if p.obligation_id.endswith(':'+name)) for name in FIXED_NAMES)
    populations={'fixed':fixed,'all_cut':all_cuts,'ctdws':directed}
    for seed in (7,11,17):
        rng=random.Random(seed)
        populations[f'random_{seed}']=tuple(rng.choice(all_cuts) for _ in range(TRACE_BUDGET))
    return populations,len(directed),len(all_cuts)

def _witness(plan,run,replay_result):
    index=run.first_discrepancy_index
    return {'trace_id':plan.trace_id,'obligation_id':plan.obligation_id,
            'operations':[x.model_dump(mode='json') for x in plan.operations],
            'mismatch_index':index,'affected_fields':run.affected_fields,
            'expected':[x.model_dump(mode='json') for x in run.expected],
            'actual':[x.model_dump(mode='json') for x in run.actual],
            'expected_final':None if not run.expected else {
                'policy':run.expected[-1].active_policy,
                'records':[r.model_dump(mode='json') for r in run.expected[-1].records],
                'ledger':run.expected[-1].ledger},
            'actual_final':None if run.final_state is None else {
                'policy':run.final_state[0],
                'records':[r.model_dump(mode='json') for r in run.final_state[1]],
                'ledger':run.final_state[2]},
            'replay':replay_result.status,
            'replay_statuses':[x.status for x in replay_result.attempts]}

def evaluate():
    if _hash('benchmarks/PHASE12_PROTOCOL.md')!=PROTOCOL_HASH:
        raise ValueError('frozen protocol changed')
    contract=TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())
    target_hash=_hash('backend/app/experimental/external_adapter/target.py')
    adapter_hash=_hash('backend/app/experimental/external_adapter/adapter.py')
    config=AdapterConfig(contract_hash=contract.authority_hash(),target_build_sha256=target_hash)
    planning_start=perf_counter()
    populations,directed_count,all_cut_count=select(contract)
    planning_seconds=perf_counter()-planning_start
    native_controls=[]
    for plan in populations['ctdws']:
        result=native_execute(contract,plan)
        native_controls.append(result.status=='COMPLETE' and not result.discrepancies)
    rows=[]
    for fault_name in FAULT_ORDER:
        fault=None if fault_name=='correct' else fault_name
        if fault not in FAULTS:raise ValueError('undeclared fault')
        for strategy,plans in populations.items():
            client=InProcessClient(create_app(contract,fault=fault))
            adapter=LocalRestAdapter(contract,config,client)
            start=perf_counter();remaining=OPERATION_BUDGET
            executed=attempted=unresolved=discrepant=confirmed=reset_count=replay_ops=0
            skipped_budget=0;first_witness=None;statuses={};trace_evidence=[];budget_skips=[]
            for plan in plans[:TRACE_BUDGET]:
                if len(plan.operations)>remaining:
                    skipped_budget+=1
                    budget_skips.append(plan.trace_id)
                    continue
                remaining-=len(plan.operations)
                run=run_plan(contract,plan,adapter)
                executed+=1;reset_count+=int(run.reset_attempted);attempted+=run.operations_attempted
                statuses[run.status]=statuses.get(run.status,0)+1
                if run.status.startswith('UNRESOLVED_'):unresolved+=1
                replay_status=None
                if run.status=='DISCREPANCY':
                    discrepant+=1
                    replay_result=replay(contract,plan,adapter,run,confirmations=2)
                    replay_status=replay_result.status
                    replay_ops+=sum(x.operations_attempted for x in replay_result.attempts)
                    reset_count+=sum(x.reset_attempted for x in replay_result.attempts)
                    if replay_result.status=='CONFIRMED':confirmed+=1
                    if first_witness is None:first_witness=_witness(plan,run,replay_result)
                trace_evidence.append({'trace_id':plan.trace_id,'obligation_id':plan.obligation_id,
                    'status':run.status,'operations_attempted':run.operations_attempted,
                    'first_discrepancy_index':run.first_discrepancy_index,
                    'affected_fields':run.affected_fields,'failure_code':run.failure_code,
                    'replay_status':replay_status})
            rows.append({'fault':fault_name,'strategy':strategy,'pool_count':len(plans),
                'executed_traces':executed,'attempted_candidate_operations':attempted,
                'replay_candidate_operations':replay_ops,'reset_attempts':reset_count,
                'skipped_by_budget':skipped_budget,'statuses':statuses,'unresolved':unresolved,
                'budget_skip_trace_ids':budget_skips,'trace_evidence':trace_evidence,
                'discrepant_traces':discrepant,'confirmed_traces':confirmed,
                'detected':confirmed>0,'request_count_including_reset_final_replay':client.requests,
                'inprocess_request_seconds_including_target':client.seconds,
                'total_seconds_including_replay':perf_counter()-start,
                'representative_witness':first_witness})
    return {'schema_version':1,'experimental_scope':'EXTERNAL_ADAPTER_EXPERIMENT_V1',
        'signed_release_authority':False,'transport':'IN_PROCESS_ASGI_NO_SOCKET',
        'protocol_sha256':PROTOCOL_HASH,'contract_hash':contract.authority_hash(),
        'adapter_config_hash':config.content_hash(),'target_source_sha256':target_hash,
        'adapter_source_sha256':adapter_hash,'directed_pool_size':directed_count,
        'all_cut_pool_size':all_cut_count,'planning_seconds':planning_seconds,
        'native_correct_controls_matching':sum(native_controls),
        'native_correct_controls_total':len(native_controls),
        'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'rows':rows}

if __name__=='__main__':print(json.dumps(evaluate(),indent=2,sort_keys=True))
