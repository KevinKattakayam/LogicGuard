"""Controlled, local oracle/observation defect worlds with explicit attribution limits."""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from backend.app.contracts.models import Observation, Status, TransitionContract, TypedOperation
from backend.app.demo.service import RefundService
from backend.app.reference.model import ReferenceModel
from backend.app.planner.synthesis import Plan
from .properties import check_properties

@dataclass(frozen=True)
class WorldReport:
    schema_version: int
    scope: str
    classification: str
    contract_hash: str
    candidate_id: str
    reference_id: str
    property_id: str
    observation_id: str
    witness_id: str
    operation_kinds: tuple[str,...]
    reference_violations: tuple[str,...]
    candidate_violations: tuple[str,...]
    differential_indices: tuple[int,...]
    raw_final_ledger_matches_normalized: bool
    raw_final_ledger_matches_candidate: bool
    assumptions: tuple[str,...]
    human_review_required: bool
    operations: tuple[dict,...]
    reference_observations: tuple[dict,...]
    candidate_observations: tuple[dict,...]
    raw_candidate_observations: tuple[dict,...]
    raw_sql_final_ledger: tuple[tuple,...]
    reference_property_status: str
    candidate_property_status: str
    operations: tuple[dict,...]
    reference_observations: tuple[dict,...]
    candidate_observations: tuple[dict,...]
    raw_candidate_observations: tuple[dict,...]
    raw_sql_final_ledger: tuple[tuple,...]
    reference_property_status: str
    candidate_property_status: str


def _reference_fault(obs: Observation, op: TypedOperation, contract: TransitionContract,
                     fault: str | None) -> Observation:
    if fault == 'STALE_APPROVAL_OUTPUT' and op.kind == 'APPROVE':
        record=next((r for r in obs.records if r.refund_id==op.refund_id),None)
        if (record and not obs.accepted and obs.reason=='APPROVAL_LIMIT' and
            obs.active_policy==contract.new_policy.version and
            record.amount_minor<=contract.old_policy.approval_limit_minor):
            changed=record.model_copy(update={'status':Status.APPROVED,'approval_policy':contract.old_policy.version})
            records=tuple(changed if r.refund_id==record.refund_id else r for r in obs.records)
            provenance=obs.provenance.model_copy(update={'approval_policy':contract.old_policy.version}) if obs.provenance else None
            return obs.model_copy(update={'accepted':True,'reason':'APPROVED','records':records,'provenance':provenance})
    if fault == 'REOPEN_REJECTED_OUTPUT' and op.kind == 'APPROVE' and obs.reason=='INVALID_STATE':
        record=next((r for r in obs.records if r.refund_id==op.refund_id),None)
        if record and record.status==Status.REJECTED:
            changed=record.model_copy(update={'status':Status.APPROVED,'approval_policy':obs.active_policy})
            records=tuple(changed if r.refund_id==record.refund_id else r for r in obs.records)
            provenance=obs.provenance.model_copy(update={'approval_policy':obs.active_policy}) if obs.provenance else None
            return obs.model_copy(update={'accepted':True,'reason':'APPROVED','records':records,'provenance':provenance})
    if fault == 'DUPLICATE_RETRY_OUTPUT' and op.kind == 'RETRY' and obs.reason=='ALREADY_PAID':
        ledger=tuple((r,a,amount*2) if r==op.refund_id else (r,a,amount) for r,a,amount in obs.ledger)
        return obs.model_copy(update={'accepted':True,'reason':'PAID','ledger':ledger})
    return obs


def run_world(contract: TransitionContract, plan: Plan, *, candidate: str='correct',
              reference_fault: str | None=None, observation_fault: str | None=None) -> WorldReport:
    if len(plan.operations)>20 or reference_fault not in (None,'STALE_APPROVAL_OUTPUT','DUPLICATE_RETRY_OUTPUT','REOPEN_REJECTED_OUTPUT') or \
       observation_fault not in (None,'DROP_FINAL_LEDGER'):
        raise ValueError('unsupported or over-bound controlled world')
    if (not plan.operations or plan.obligation_id.split(':',1)[0]!=contract.authority_hash()[:12] or
        len({op.operation_id for op in plan.operations})!=len(plan.operations) or
        sum(op.kind=='ACTIVATE' for op in plan.operations)!=1 or
        (reference_fault in ('STALE_APPROVAL_OUTPUT','REOPEN_REJECTED_OUTPUT') and plan.operations[-1].kind!='APPROVE') or
        (reference_fault=='DUPLICATE_RETRY_OUTPUT' and plan.operations[-1].kind!='RETRY') or
        (observation_fault=='DROP_FINAL_LEDGER' and plan.operations[-1].kind!='OBSERVE')):
        raise ValueError('controlled world requires a contract-bound complete supported trace')
    ref=ReferenceModel(contract)
    target=RefundService(contract,fault=None if candidate=='correct' else candidate)
    expected=[];raw=[];normalized=[]
    try:
        for op in plan.operations:
            e=_reference_fault(ref.apply(op),op,contract,reference_fault)
            a=target.execute(op)
            n=a.model_copy(update={'ledger':()}) if observation_fault=='DROP_FINAL_LEDGER' and op==plan.operations[-1] and op.kind=='OBSERVE' else a
            expected.append(e);raw.append(a);normalized.append(n)
        sql_ledger=tuple(tuple(row) for row in target.db.execute(
            'SELECT refund_id,account,amount FROM payouts ORDER BY refund_id'))
    finally:
        target.db.close()
    expected=tuple(expected);raw=tuple(raw);normalized=tuple(normalized)
    ep=check_properties(contract,plan.operations,expected)
    cp=check_properties(contract,plan.operations,normalized)
    diffs=tuple(i for i,(a,b) in enumerate(zip(expected,normalized)) if a!=b)
    raw_match=normalized[-1].ledger==sql_ledger
    direct_match=raw[-1].ledger==sql_ledger
    if ep.status=='UNRESOLVED' or cp.status=='UNRESOLVED' or not direct_match:
        classification='UNRESOLVED'
    elif not raw_match:
        classification='OBSERVATION_CONFLICT'
    elif ep.violations and cp.violations and set(ep.violations)&set(cp.violations):
        classification='SHARED_SEMANTIC_VIOLATION'
    elif diffs and ep.violations and not cp.violations:
        classification='REFERENCE_DISAGREEMENT'
    elif diffs and cp.violations and not ep.violations:
        classification='APPLICATION_DISCREPANCY'
    elif diffs or ep.violations or cp.violations:
        classification='UNRESOLVED'
    else:
        classification='BOUNDED_AGREEMENT'
    property_id=sha256(Path(__file__).with_name('properties.py').read_bytes()).hexdigest()
    return WorldReport(2,'UNSIGNED_V2A_EXPERIMENT',classification,contract.authority_hash(),
        candidate,'ReferenceModel.v1'+(':'+reference_fault if reference_fault else ''),property_id,
        'SQLite.atomic.v1'+(':'+observation_fault if observation_fault else ''),plan.trace_id,
        tuple(op.kind for op in plan.operations),ep.violations,cp.violations,diffs,raw_match,direct_match,
        ('author-approved synthetic contract','atomic target snapshots','property semantics remain author interpreted'),True,
        tuple(op.model_dump(mode='json') for op in plan.operations),
        tuple(obs.model_dump(mode='json') for obs in expected),
        tuple(obs.model_dump(mode='json') for obs in normalized),
        tuple(obs.model_dump(mode='json') for obs in raw),sql_ledger,ep.status,cp.status)
