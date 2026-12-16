"""Bounded experimental witness reduction and compatible-world interventions."""
from dataclasses import dataclass, replace
from time import perf_counter
from .execute import execute_scenario
from .checker import check_history
from .replay_v2 import replay_scenario

INVALID='NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'
VALID='VALID_EXPLANATION_FOUND'


def violation_kind(contract, scenario, history):
    """Business-effect identity, rather than any unrelated invalid checker result."""
    if history.final_state is None:return None
    ledger=history.final_state.observation.ledger
    name=scenario.obligation_id.rsplit(':',1)[-1]
    locals_=tuple(x.completion.local for x in history.operations)
    if any(x is None or not x.accepted for x in locals_):return None
    if name=='capacity_competition':
        account=scenario.probes[0].account_id
        paid=sum(amount for _,owner,amount in ledger if owner==account)
        active=history.final_state.observation.active_policy
        cap=(contract.old_policy if active==contract.old_policy.version else contract.new_policy).aggregate_cap_minor
        if paid>cap:return 'ACCOUNT_CAP_EXCEEDED'
    if name=='same_refund_retry':
        refund=scenario.probes[0].refund_id
        amount=next((x.amount_minor for x in history.final_state.observation.records if x.refund_id==refund),None)
        paid=sum(value for rid,_,value in ledger if rid==refund)
        if amount is not None and paid>amount:return 'DUPLICATE_FINANCIAL_EFFECT'
    return None


@dataclass(frozen=True)
class ReductionResult:
    status:str
    original_setup:int
    reduced_setup:int
    attempts:int
    candidate_operations:int
    seconds:float
    replay_status:str|None
    scenario:object


def minimize_witness(contract,scenario,original,*,fault,max_attempts=12):
    if not 1<=max_attempts<=12:raise ValueError('reduction bound outside 1..12')
    start=perf_counter()
    wanted=violation_kind(contract,scenario,original)
    if wanted is None or check_history(contract,original).status!=INVALID:
        return ReductionResult('UNSUPPORTED_ORIGINAL',len(scenario.setup),len(scenario.setup),0,0,
                               perf_counter()-start,None,scenario)
    current=scenario;attempts=0;operations=0;replay_status=None
    for i in range(len(scenario.setup)):
        if attempts>=max_attempts:break
        if i>=len(current.setup) or current.setup[i].kind=='ACTIVATE':continue
        trial=replace(current,setup=current.setup[:i]+current.setup[i+1:])
        attempts+=1;operations+=len(trial.setup)+3
        try:
            h=execute_scenario(contract,trial,fault=fault,run_id=f'reduce-{attempts}')
            if (check_history(contract,h).status!=INVALID or
                violation_kind(contract,trial,h)!=wanted or
                max(x.invocation.event_index for x in h.operations)>=min(x.completion.event_index for x in h.operations)):
                continue
            replay=replay_scenario(contract,trial,h,fault=fault,repetitions=2)
            operations+=2*(len(trial.setup)+3)
            replay_status=replay.status
            if replay.status=='CONFIRMED':current=trial
        except (ValueError,TimeoutError):
            continue
    return ReductionResult('REDUCED' if len(current.setup)<len(scenario.setup) else 'UNCHANGED',
                           len(scenario.setup),len(current.setup),attempts,operations,
                           perf_counter()-start,replay_status,current)


def diagnose(contract,scenario,original,*,fault):
    wanted=violation_kind(contract,scenario,original)
    if wanted is None or check_history(contract,original).status!=INVALID:
        return {'status':'UNSUPPORTED_ORIGINAL','worlds':[]}
    interventions=(('SERIALIZE',{'fault':fault,'overlap':False}),
                   ('CORRECT_TARGET',{'fault':None,'overlap':True}))
    def execute_world(label,changes,series):
        start=perf_counter()
        try:
            h=execute_scenario(contract,scenario,run_id=f'diagnose-{series}-{label}',**changes)
            result=check_history(contract,h)
            return {'intervention':label,'changed_condition':'overlap' if label=='SERIALIZE' else 'candidate fault',
                    'status':result.status,'violation_kind':violation_kind(contract,scenario,h),
                    'candidate_operations':len(scenario.setup)+3,'seconds':perf_counter()-start,
                    'history':h.model_dump(mode='json')}
        except Exception as exc:
            return {'intervention':label,'status':'INFRASTRUCTURE_ERROR','error':type(exc).__name__,
                    'candidate_operations_attempted':len(scenario.setup)+3,'seconds':perf_counter()-start}
    worlds=[execute_world(label,changes,'exhaustive') for label,changes in interventions]
    # Both dimensions are needed to retain the two declared behavioural associations.
    # Selection is sequential, but cannot stop after the first conforming world.
    adaptive=[execute_world(*interventions[0],'adaptive')]
    if adaptive[0]['status']!=VALID or adaptive[0]['violation_kind'] is None:
        adaptive.append(execute_world(*interventions[1],'adaptive'))
    agreement=tuple((x['status'],x.get('violation_kind')) for x in worlds)==tuple(
        (x['status'],x.get('violation_kind')) for x in adaptive)
    return {'status':'COMPLETE' if agreement and all(x['status']==VALID for x in worlds) else 'UNRESOLVED',
            'worlds':worlds,'adaptive':adaptive,'adaptive_worlds':len(adaptive),
            'exhaustive_worlds':len(worlds),'agreement':agreement,
            'interpretation':'compatible interventions are behavioural associations, not source-code proof'}
