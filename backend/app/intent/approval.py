"""Explicit local reviewer action; no model or offline analyzer may approve."""
from dataclasses import dataclass
from backend.app.contracts.models import TransitionClause, ContractApproval, TransitionContract
from backend.app.contracts.validation import diagnose
from backend.app.intent.models import ChangeRequest, IntentAnalysisResult, ApprovalRecord
from backend.app.intent.consistency import check_consistency


@dataclass(frozen=True)
class ApprovedIntent:
    contract: TransitionContract
    record: ApprovalRecord


def approve(request: ChangeRequest, analysis: IntentAnalysisResult,
            selected: dict[str,str], reviewer_id: str, event_id: str) -> ApprovedIntent:
    if not reviewer_id or not event_id or reviewer_id.startswith('model:'):
        raise ValueError('explicit local reviewer and event required')
    source_hashes=tuple((s.source_id,s.content_hash) for s in request.sources)
    if analysis.request_id!=request.request_id or analysis.source_hashes!=source_hashes:
        raise ValueError('stale requirement analysis')
    if check_consistency(request,analysis):
        raise ValueError('contract conflict requires resolution')
    if any(a.status!='SUPPORTED' for a in analysis.ambiguities):
        raise ValueError('unsupported ambiguity requires clarification')
    fields={h.field for h in analysis.hypotheses}
    if set(selected)!=fields:
        raise ValueError('one reviewed selection required for each proposed field')
    chosen=[]
    for field in sorted(fields):
        h=next((x for x in analysis.hypotheses if x.field==field and x.hypothesis_id==selected[field]),None)
        if h is None:
            raise ValueError('selected hypothesis not present in grounded analysis')
        for span in h.evidence:request.verify_span(span)
        chosen.append(h)
    rules={x.subject:x.rule for x in request.draft_contract.clauses}
    rules.update({h.field:h.value for h in chosen})
    clauses=tuple(TransitionClause(subject=s,rule=r) for s,r in sorted(rules.items()))
    draft=request.draft_contract.model_copy(update={'clauses':clauses,'approval':ContractApproval(status='DRAFT')})
    contract=draft.model_copy(update={'approval':ContractApproval(status='APPROVED',approver_id=reviewer_id,
                                                                 approved_hash=draft.authority_hash())})
    errors=diagnose(contract)
    if errors:raise ValueError([e.model_dump() for e in errors])
    record=ApprovalRecord(request_id=request.request_id,source_hashes=source_hashes,
        policy_hashes=(contract.old_policy.content_hash(),contract.new_policy.content_hash()),
        selected_hypothesis_ids=tuple(h.hypothesis_id for h in chosen),
        resolved_ambiguity_ids=tuple(a.ambiguity_id for a in analysis.ambiguities),
        contract_hash=contract.authority_hash(),contract_schema_version=contract.schema_version,
        reviewer_id=reviewer_id,approval_event_id=event_id)
    return ApprovedIntent(contract,record)


def verify_approval(request: ChangeRequest, approved: ApprovedIntent) -> None:
    c,r=approved.contract,approved.record
    if r.status!='APPROVED' or r.request_id!=request.request_id or \
       r.source_hashes!=tuple((s.source_id,s.content_hash) for s in request.sources) or \
       r.policy_hashes!=(c.old_policy.content_hash(),c.new_policy.content_hash()) or \
       r.contract_hash!=c.authority_hash() or r.contract_schema_version!=c.schema_version or \
       c.approval.approver_id!=r.reviewer_id or c.approval.approved_hash!=r.contract_hash:
        raise ValueError('stale or incompatible intent approval')
    if c.old_policy!=request.draft_contract.old_policy or c.new_policy!=request.draft_contract.new_policy:
        raise ValueError('authoritative policy snapshot changed')
