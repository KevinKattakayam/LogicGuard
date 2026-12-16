"""Unsigned, bounded corrective-hypothesis validation for reviewed local variants."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from typing import Literal
from pydantic import Field
from backend.app.contracts.models import StrictModel,TransitionContract,TypedOperation
from backend.app.planner.synthesis import Plan,synthesize
from backend.app.planner.interactions import synthesize_interactions
from .adapter import AdapterConfig,InProcessClient,LocalRestAdapter
from .target import create_app
from .runner import AdapterRun,run_plan,replay

ORIGINALS=('stale_pending','aggregate_bypass','duplicate_retry')
CANDIDATES={
 'stale_pending':('correct','stale_exact_guard','reject_all_new_approvals','duplicate_retry','stale_pending'),
 'aggregate_bypass':('correct','cap_exact_guard','reject_all_new_payments','aggregate_bypass'),
 'duplicate_retry':('correct','retry_exact_guard','retry_always_denied','duplicate_retry'),
}
OBLIGATIONS={'stale_pending':'pending','aggregate_bypass':'aggregate','duplicate_retry':'retry'}
CATEGORIES={'correct':'TARGETED_CORRECTION','stale_exact_guard':'PARTIAL_CORRECTION',
 'cap_exact_guard':'PARTIAL_CORRECTION','retry_exact_guard':'PARTIAL_CORRECTION',
 'reject_all_new_approvals':'OVER_RESTRICTIVE','reject_all_new_payments':'OVER_RESTRICTIVE',
 'retry_always_denied':'OVER_RESTRICTIVE','duplicate_retry':'RETRY_DEFECT_OR_REGRESSION',
 'stale_pending':'UNRESOLVED_ORIGINAL','aggregate_bypass':'UNRESOLVED_ORIGINAL'}

class CorrectionHypothesis(StrictModel):
    schema_version: Literal[1]=1
    hypothesis_id: str = Field(min_length=1,max_length=100)
    original_fault: Literal['stale_pending','aggregate_bypass','duplicate_retry']
    candidate_mode: str = Field(min_length=1,max_length=50)
    contract_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    original_candidate_identity: str = Field(pattern=r'^[0-9a-f]{64}$')
    candidate_identity: str = Field(pattern=r'^[0-9a-f]{64}$')
    target_source_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    original_witness_id: str
    affected_operation: str
    obligation_id: str
    policy_relationship: Literal['CROSSES_ACTIVATION'] = 'CROSSES_ACTIVATION'
    incorrect_effect: str
    expected_effect: str
    category: str
    assumptions: tuple[str,...]
    potentially_affected_obligations: tuple[str,...]
    required_evidence: tuple[str,...]
    signed_release_authority: Literal[False]=False

def identity(contract_hash: str, target_hash: str, mode: str) -> str:
    return sha256(json.dumps((contract_hash,target_hash,mode),separators=(',',':')).encode()).hexdigest()

def _plan(contract,name):
    return next(p for p in synthesize(contract) if p.obligation_id.endswith(':'+name))

def _changed(plan, operations, reason):
    ops=tuple(operations)
    digest=sha256(json.dumps([x.model_dump(mode='json') for x in ops],sort_keys=True).encode()).hexdigest()[:16]
    return Plan(digest,plan.obligation_id,ops,next(i for i,x in enumerate(ops) if x.kind=='ACTIVATE'),reason)

def nearby(contract):
    """Four predeclared nearby plans constructed from actual approved values."""
    pending=_plan(contract,'pending');cap=_plan(contract,'aggregate');retry=_plan(contract,'retry')
    p=list(pending.operations)
    p[0]=p[0].model_copy(update={'amount_minor':contract.new_policy.approval_limit_minor+2})
    c=list(cap.operations)
    last_create=max(i for i,x in enumerate(c) if x.kind=='CREATE')
    c[last_create]=c[last_create].model_copy(update={'amount_minor':c[last_create].amount_minor+1})
    r=[x.model_copy(update={'refund_id':'r2'}) if x.kind!='ACTIVATE' else x for x in retry.operations]
    a=(TypedOperation(kind='CREATE',operation_id='approved-retry-0',refund_id='r2',account_id='a1',amount_minor=1),
       TypedOperation(kind='APPROVE',operation_id='approved-retry-1',refund_id='r2',account_id='a1',
                      actor_role=contract.old_policy.approver_roles[0]),
       TypedOperation(kind='ACTIVATE',operation_id='approved-retry-2',refund_id='sys',account_id='a1'),
       TypedOperation(kind='RETRY',operation_id='approved-retry-3',refund_id='r2',account_id='a1'))
    return {'stale_pending':_changed(pending,p,'near pending limit +2'),
            'aggregate_bypass':_changed(cap,c,'near active cap +2'),
            'duplicate_retry':_changed(retry,r,'paid retry on distinct refund'),
            'approved_retry':_changed(retry,a,'approved RETRY is a permitted payment')}

def scenario_sets(contract,original_fault):
    directed=synthesize(contract)
    original=_plan(contract,OBLIGATIONS[original_fault])
    first={}
    for plan in directed:first.setdefault(plan.obligation_id.rsplit(':',1)[-1],plan)
    fixed=tuple(first[n] for n in ('pending','prior_approval','retry','rejected','aggregate'))
    near=nearby(contract)
    broad=directed+tuple(near.values())
    relevant=[near[original_fault]]
    if original_fault=='duplicate_retry':relevant.append(near['approved_retry'])
    interactions=[x.plan for x in synthesize_interactions(contract) if x.status=='READY' and x.plan]
    ordered=[original,*relevant,*interactions,*directed]
    seen=set();selected=[]
    for plan in ordered:
        if plan.trace_id not in seen:
            seen.add(plan.trace_id);selected.append(plan)
    return {'witness_only':(original,), 'fixed':fixed, 'broad':broad, 'contract_directed':tuple(selected)}

def adapter_for(contract,config,mode):
    return LocalRestAdapter(contract,config,InProcessClient(create_app(contract,fault=None if mode=='correct' else mode)))

def original_evidence(contract,config,fault):
    plan=_plan(contract,OBLIGATIONS[fault]);adapter=adapter_for(contract,config,fault)
    result=run_plan(contract,plan,adapter)
    confirmation=replay(contract,plan,adapter,result,confirmations=2)
    if result.status!='DISCREPANCY' or confirmation.status!='CONFIRMED':
        raise ValueError('original defect lacks a replay-confirmed witness')
    return plan,result,confirmation

def hypothesis(contract,config,fault,mode,original: AdapterRun):
    if mode not in CANDIDATES[fault]:raise ValueError('candidate outside frozen matrix')
    index=original.first_discrepancy_index
    expected=original.expected[index];actual=original.actual[index]
    plan=_plan(contract,OBLIGATIONS[fault])
    return CorrectionHypothesis(hypothesis_id=f'{fault}:{mode}',original_fault=fault,
        candidate_mode=mode,contract_hash=contract.authority_hash(),
        original_candidate_identity=identity(contract.authority_hash(),config.target_build_sha256,fault),
        candidate_identity=identity(contract.authority_hash(),config.target_build_sha256,mode),
        target_source_sha256=config.target_build_sha256,original_witness_id=plan.trace_id,
        affected_operation=plan.operations[index].kind,obligation_id=plan.obligation_id,
        incorrect_effect=actual.reason,expected_effect=expected.reason,category=CATEGORIES[mode],
        assumptions=('approved sample contract','disposable local target','candidate mode selected by trusted harness'),
        potentially_affected_obligations=tuple(sorted({p.obligation_id for p in synthesize(contract)})),
        required_evidence=('original replay','candidate witness replay','boundary probes',
                           'interaction plans','unaffected obligations','quiescent final state'))

@dataclass(frozen=True)
class CandidateResult:
    decision: str
    hypothesis: CorrectionHypothesis
    strategy: str
    original_witness_status: str
    original_replay_statuses: tuple[str,...]
    tested: tuple[dict,...]
    unresolved: tuple[str,...]
    traces: int
    operations: int
    replay_operations: int
    request_count: int
    request_seconds: float
    seconds: float
    human_review_required: bool=True
    signed_release_authority: bool=False

def validate_candidate(contract,config,hypothesis_record,plans,strategy,*,trace_budget=17,operation_budget=90):
    if hypothesis_record.contract_hash!=contract.authority_hash() or \
       hypothesis_record.target_source_sha256!=config.target_build_sha256 or \
       hypothesis_record.candidate_identity!=identity(contract.authority_hash(),config.target_build_sha256,
                                                      hypothesis_record.candidate_mode) or \
       hypothesis_record.candidate_mode not in CANDIDATES[hypothesis_record.original_fault]:
        raise ValueError('candidate integrity or applicability mismatch')
    if trace_budget<0 or trace_budget>17 or operation_budget<0 or operation_budget>90:
        raise ValueError('outside frozen budget')
    start=perf_counter();adapter=adapter_for(contract,config,hypothesis_record.candidate_mode)
    remaining=operation_budget;tested=[];unresolved=[];operations=replay_ops=0;traces=0
    original_status='NOT_EXECUTED';original_replays=()
    for plan in plans[:trace_budget]:
        if len(plan.operations)>remaining:
            unresolved.append(plan.trace_id+':BUDGET')
            continue
        remaining-=len(plan.operations);result=run_plan(contract,plan,adapter)
        traces+=1;operations+=result.operations_attempted
        mismatch=result.first_discrepancy_index
        tested.append({'trace_id':plan.trace_id,'obligation_id':plan.obligation_id,
            'status':result.status,'operations':result.operations_attempted,
            'mismatch_index':mismatch,'affected_fields':result.affected_fields,
            'expected_reason':None if mismatch is None else result.expected[mismatch].reason,
            'actual_reason':None if mismatch is None else result.actual[mismatch].reason,
            'expected_ledger':None if mismatch is None else result.expected[mismatch].ledger,
            'actual_ledger':None if mismatch is None else result.actual[mismatch].ledger,
            'failure_code':result.failure_code})
        if result.status.startswith('UNRESOLVED_') or result.status=='INCOMPATIBLE_PLAN':
            unresolved.append(plan.trace_id+':'+result.status)
        if plan.trace_id==hypothesis_record.original_witness_id:
            original_status=result.status
            attempts=tuple(run_plan(contract,plan,adapter) for _ in range(2))
            replay_ops+=sum(x.operations_attempted for x in attempts)
            original_replays=tuple(x.status for x in attempts)
            if any(x.status.startswith('UNRESOLVED_') for x in attempts):
                unresolved.append(plan.trace_id+':REPLAY_INCOMPLETE')
            elif any(x.status!=result.status or x.final_state!=result.final_state for x in attempts):
                unresolved.append(plan.trace_id+':REPLAY_UNSTABLE')
    if original_status=='NOT_EXECUTED':unresolved.append(hypothesis_record.original_witness_id+':MISSING_ORIGINAL')
    if unresolved:decision='UNRESOLVED'
    elif any(x['status']=='DISCREPANCY' for x in tested):decision='REJECTED'
    elif all(x['status']=='MATCH' for x in tested) and original_status=='MATCH' and \
         original_replays==('MATCH','MATCH'):
        decision='BOUNDED_PASS'
    else:decision='UNRESOLVED'
    client=adapter.client
    return CandidateResult(decision,hypothesis_record,strategy,original_status,original_replays,
        tuple(tested),tuple(unresolved),traces,operations,replay_ops,client.requests,client.seconds,
        perf_counter()-start)
