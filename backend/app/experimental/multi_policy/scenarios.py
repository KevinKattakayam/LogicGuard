"""Reachable, policy-value-derived finite history population frozen for Phase 14."""
from backend.app.contracts.models import (TransitionContract, PolicySnapshot, PolicyChange,
    ContractApproval, TypedOperation)
from .models import (PolicyHistorySpec, TransitionEdge, PolicyActivationEvent,
                     PolicyHistory, HistoryStep)

CONFIGS = {
    'A': ((100,300),(60,160),(80,220)),
    'B': ((90,250),(40,130),(70,180)),
}
POOL = ('two_pending','two_retry','three_chain','rollback_pending','rollback_cap',
        'rollback_retry','rollback_provenance','three_then_rollback')


def make_spec(config: str) -> PolicyHistorySpec:
    from pathlib import Path
    if config not in CONFIGS:raise ValueError('configuration outside frozen matrix')
    base = TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())
    a,b,c = CONFIGS[config]
    p1 = PolicySnapshot(version='v1',approval_limit_minor=a[0],aggregate_cap_minor=a[1])
    p2 = PolicySnapshot(version='v2',approval_limit_minor=b[0],aggregate_cap_minor=b[1])
    p3 = PolicySnapshot(version='v3',approval_limit_minor=c[0],aggregate_cap_minor=c[1])
    base = base.model_copy(update={'contract_id':'phase14-'+config,'old_policy':p1,'new_policy':p2,
        'change':PolicyChange(from_version='v1',to_version='v2',activation_id='edge-v1-v2'),
        'approval':ContractApproval(status='DRAFT')})
    base = base.model_copy(update={'approval':ContractApproval(status='APPROVED',
        approver_id='author-experimental',approved_hash=base.authority_hash())})
    return PolicyHistorySpec(base_contract=base,third_policy=p3,edges=(
        TransitionEdge(source='v1',target='v2',kind='ACTIVATE'),
        TransitionEdge(source='v2',target='v3',kind='ACTIVATE'),
        TransitionEdge(source='v2',target='v1',kind='ROLLBACK'),
        TransitionEdge(source='v3',target='v1',kind='ROLLBACK')))


def _history(spec: PolicyHistorySpec, name: str, commands: list[tuple]) -> PolicyHistory:
    steps=[]
    for i,entry in enumerate(commands,1):
        sid=f's{i}'
        if entry[0] in ('ACTIVATE','ROLLBACK'):
            event=PolicyActivationEvent(event_id=f'e{i}',from_policy=entry[1],
                to_policy=entry[2],kind=entry[0])
            steps.append(HistoryStep(step_id=sid,activation=event))
        else:
            kind,refund,account,amount = entry[:4]
            role = entry[4] if len(entry)>4 else None
            steps.append(HistoryStep(step_id=sid,operation=TypedOperation(kind=kind,
                operation_id=f'o{i}',refund_id=refund,account_id=account,
                amount_minor=amount,actor_role=role)))
    return PolicyHistory(history_id=f'{spec.base_contract.contract_id}:{name}',
        spec_hash=spec.content_hash(),steps=tuple(steps))


def plans(spec: PolicyHistorySpec) -> dict[str,PolicyHistory]:
    p1,p2,p3=spec.policies
    role=p1.approver_roles[0]
    def cr(refund,amount,account='a1'):return ('CREATE',refund,account,amount)
    def ap(refund,account='a1'):return ('APPROVE',refund,account,None,role)
    def pay(refund,account='a1'):return ('DISBURSE',refund,account,None)
    def retry(refund,account='a1'):return ('RETRY',refund,account,None)
    to2=('ACTIVATE','v1','v2');to3=('ACTIVATE','v2','v3')
    back2=('ROLLBACK','v2','v1');back3=('ROLLBACK','v3','v1')
    pending_amount=p2.approval_limit_minor+1
    if pending_amount>p1.approval_limit_minor:
        raise ValueError('pending distinction infeasible under frozen policy values')
    filled=[];remaining=p1.aggregate_cap_minor;index=0
    while remaining:
        index+=1;value=min(remaining,p1.approval_limit_minor)
        rid=f'h{index}'
        filled.extend((cr(rid,value),ap(rid),pay(rid)))
        remaining-=value
    populations={
        'two_pending':[cr('r1',pending_amount),to2,ap('r1')],
        'two_retry':[cr('r1',1),ap('r1'),pay('r1'),to2,retry('r1')],
        'three_chain':[to2,cr('r1',min(p2.approval_limit_minor,p3.approval_limit_minor)),
                       ap('r1'),to3,pay('r1')],
        'rollback_pending':[cr('r1',pending_amount),to2,back2,ap('r1')],
        'rollback_cap':[ *filled,to2,back2,cr('p',1),ap('p'),pay('p')],
        'rollback_retry':[cr('r1',1),ap('r1'),pay('r1'),to2,back2,retry('r1')],
        'rollback_provenance':[to2,cr('r1',1),ap('r1'),pay('r1'),back2],
        'three_then_rollback':[to2,cr('r1',1),ap('r1'),to3,pay('r1'),back3,retry('r1')],
    }
    result={name:_history(spec,name,populations[name]) for name in POOL}
    if any(len(h.steps)>min(24,spec.base_contract.max_actions) for h in result.values()):
        raise ValueError('generated history exceeds declared action bound')
    return result
