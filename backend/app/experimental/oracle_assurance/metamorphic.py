"""Bounded, explicitly preconditioned relations over separate fresh target runs."""
from __future__ import annotations
from dataclasses import dataclass
from backend.app.contracts.models import TransitionContract, TypedOperation
from backend.app.demo.service import RefundService
from backend.app.planner.synthesis import Plan, synthesize

@dataclass(frozen=True)
class RelationReport:
    relation_id: str
    status: str
    histories: int
    operations: int
    reason: str


def _execute(contract, operations, candidate):
    service=RefundService(contract,fault=None if candidate=='correct' else candidate)
    try:return tuple(service.execute(op) for op in operations)
    finally:service.db.close()


def _projection(obs, account_map):
    return (obs.accepted,obs.reason,obs.active_policy,
        tuple((r.refund_id,account_map.get(r.account_id,r.account_id),r.amount_minor,r.status,
               r.creation_policy,r.approval_policy,r.payout_policy) for r in obs.records),
        tuple((r,account_map.get(a,a),v) for r,a,v in obs.ledger),
        None if obs.provenance is None else (obs.provenance.creation_policy,obs.provenance.approval_policy,
             obs.provenance.payout_policy,obs.provenance.retry_policy,obs.provenance.activation_id,
             account_map.get(obs.provenance.account_id,obs.provenance.account_id)))


def account_rename(contract: TransitionContract, plan: Plan, candidate: str) -> RelationReport:
    if len(plan.operations)>20 or any(op.account_id not in ('a1','a2') for op in plan.operations):
        return RelationReport('ACCOUNT_RENAME','INAPPLICABLE',0,0,'account vocabulary or length outside declared fragment')
    mapping={'a1':'z1','a2':'z2'};reverse={v:k for k,v in mapping.items()}
    renamed=tuple(op.model_copy(update={'account_id':mapping[op.account_id]}) for op in plan.operations)
    left=_execute(contract,plan.operations,candidate);right=_execute(contract,renamed,candidate)
    status='SATISFIED' if all(_projection(a,{})==_projection(b,reverse) for a,b in zip(left,right)) else 'VIOLATED'
    return RelationReport('ACCOUNT_RENAME',status,2,len(plan.operations)*2,
        'global policy and preserved authorization roles; accounts consistently renamed')


def unrelated_account(contract: TransitionContract, candidate: str) -> RelationReport:
    # One small-cap configuration permits a reachable a2 settlement of the whole
    # account cap while an independent one-minor-unit a1 payout remains eligible.
    cap=contract.new_policy.aggregate_cap_minor
    if (cap>contract.old_policy.approval_limit_minor or cap>contract.old_policy.aggregate_cap_minor or
        contract.new_policy.approval_limit_minor<1 or contract.max_actions<10 or contract.max_records<2):
        return RelationReport('UNRELATED_ACCOUNT_STATE','INAPPLICABLE',0,0,'one-record competing setup is not reachable under approved limits/bounds')
    def op(kind,i,refund,account,amount=None,role=None):
        return TypedOperation(kind=kind,operation_id=f'mr-{i}',refund_id=refund,account_id=account,
                              amount_minor=amount,actor_role=role)
    a1=(op('CREATE',1,'r1','a1',1),op('ACTIVATE',2,'sys','a1'),
        op('APPROVE',3,'r1','a1',role=contract.new_policy.approver_roles[0]),op('DISBURSE',4,'r1','a1'))
    a2=(op('CREATE',5,'r2','a2',cap),op('APPROVE',6,'r2','a2',role=contract.old_policy.approver_roles[0]),
        op('DISBURSE',7,'r2','a2'))
    extra=(a1[0],)+a2+a1[1:]
    left=_execute(contract,a1,candidate);right=_execute(contract,extra,candidate)
    # The added account may alter global record count but must not alter a1's
    # payment decision or a1's ledger/record projection in this reachable fixture.
    final_left,final_right=left[-1],right[-1]
    proj=lambda x:(x.accepted,x.reason,
        tuple(r for r in x.records if r.account_id=='a1'),
        tuple(row for row in x.ledger if row[1]=='a1'))
    return RelationReport('UNRELATED_ACCOUNT_STATE','SATISFIED' if proj(final_left)==proj(final_right) else 'VIOLATED',
        2,len(a1)+len(extra),'a2 settlement is valid and account caps are account scoped')


def paid_retry(contract: TransitionContract, candidate: str) -> RelationReport:
    plan=next((p for p in synthesize(contract) if p.obligation_id.endswith(':retry')),None)
    if plan is None or len(plan.operations)>20:
        return RelationReport('PAID_RETRY_FINANCIAL_STABILITY','INAPPLICABLE',0,0,'reachable paid retry witness unavailable')
    obs=_execute(contract,plan.operations,candidate)
    index=next(i for i,op in enumerate(plan.operations) if op.kind=='RETRY')
    if index==0 or not any(x[0]==plan.operations[index].refund_id for x in obs[index-1].ledger):
        return RelationReport('PAID_RETRY_FINANCIAL_STABILITY','UNRESOLVED',1,len(plan.operations),'prior settlement not observed')
    return RelationReport('PAID_RETRY_FINANCIAL_STABILITY',
        'SATISFIED' if obs[index-1].ledger==obs[index].ledger else 'VIOLATED',1,len(plan.operations),
        'approved completed rule forbids another financial effect from a paid retry')


def invalid_activation_commutation(contract: TransitionContract) -> RelationReport:
    if contract.rule('pending')=='ACTIVE_POLICY' and contract.old_policy.approval_limit_minor!=contract.new_policy.approval_limit_minor:
        return RelationReport('APPROVAL_COMMUTES_WITH_ACTIVATION','INAPPLICABLE',0,0,
            'approval is intentionally sensitive to activation under the approved clause')
    return RelationReport('APPROVAL_COMMUTES_WITH_ACTIVATION','UNRESOLVED',0,0,
        'relation not established for this policy configuration')
