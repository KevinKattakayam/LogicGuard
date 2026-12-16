"""Inspection-only recommendation records derived from checked local evidence."""
from typing import Literal
from pydantic import Field
from backend.app.contracts.models import StrictModel
from .correction import identity

ACTION={
 'correct':'Review the separately implemented contract-conforming target as a correction candidate.',
 'stale_exact_guard':'Review the amount-specific pending-policy guard; nearby values may still use the old policy.',
 'reject_all_new_approvals':'Review the broad post-activation approval denial for lost eligible approvals.',
 'cap_exact_guard':'Review the one-boundary cap guard; other crossings may remain unprotected.',
 'reject_all_new_payments':'Review the broad post-activation payment denial for lost eligible payouts.',
 'retry_exact_guard':'Review the refund-identifier-specific retry guard for other refunds.',
 'retry_always_denied':'Review the retry denial against approved refunds that may still be paid.',
 'duplicate_retry':'Review duplicate settlement effects under retry before adopting this variant.',
 'stale_pending':'Review active-policy selection for pending approvals.',
 'aggregate_bypass':'Review account-scoped active aggregate-cap enforcement.',
}

class CorrectionRecommendation(StrictModel):
    schema_version: Literal[1]=1
    experimental_scope: Literal['CORRECTIVE_RECOMMENDATION_EXPERIMENT_V1'] = 'CORRECTIVE_RECOMMENDATION_EXPERIMENT_V1'
    original_fault: str
    contract_hash: str
    obligation_id: str
    original_witness_id: str
    original_expected_reason: str
    original_actual_reason: str
    original_replay_status: str
    candidate_identity: str
    candidate_mode: str
    corrective_hypothesis: str
    original_witness_status: str
    candidate_replay_statuses: tuple[str,...]
    checked_trace_ids: tuple[str,...]
    checked_obligations: tuple[str,...]
    discrepancy_trace_ids: tuple[str,...]
    unresolved: tuple[str,...]
    decision: Literal['BOUNDED_PASS','REJECTED','UNRESOLVED']
    limitations: tuple[str,...] = ('finite author-created synthetic suite',
        'candidate mechanism is a hypothesis, not a proven root cause',
        'local target and adapter are trusted; no runtime attestation')
    human_review_required: Literal[True]=True
    signed_release_authority: Literal[False]=False

def from_evidence(original: dict,row: dict) -> CorrectionRecommendation:
    if row['original_fault']!=original['fault'] or \
       row['hypothesis']['original_witness_id']!=original['witness_id'] or \
       row['hypothesis']['original_candidate_identity']!=original['candidate_identity'] or \
       row['hypothesis']['candidate_identity']!=row['candidate_identity'] or \
       row['candidate_identity']!=identity(row['hypothesis']['contract_hash'],
            row['hypothesis']['target_source_sha256'],row['candidate_mode']) or \
       row['candidate_mode'] not in ACTION:
        raise ValueError('recommendation evidence identity mismatch')
    checks=row['tested'];unresolved=tuple(row['unresolved'])
    discrepant=tuple(x['trace_id'] for x in checks if x['status']=='DISCREPANCY')
    if row['decision']=='BOUNDED_PASS' and (not checks or
        len(checks)!=row['traces'] or
        original['witness_id'] not in {x['trace_id'] for x in checks} or
        unresolved or discrepant or
        row['original_witness_status']!='MATCH' or
        tuple(row['original_replay_statuses'])!=('MATCH','MATCH') or
        any(x['status']!='MATCH' for x in checks)):
        raise ValueError('semantically incomplete bounded PASS')
    if row['decision']=='REJECTED' and not discrepant:
        raise ValueError('rejection has no discrepancy evidence')
    if row['decision']=='UNRESOLVED' and not unresolved:
        raise ValueError('unresolved decision has no unresolved evidence')
    return CorrectionRecommendation(original_fault=original['fault'],
        contract_hash=row['hypothesis']['contract_hash'],obligation_id=original['obligation_id'],
        original_witness_id=original['witness_id'],
        original_expected_reason=original['expected']['reason'],
        original_actual_reason=original['actual']['reason'],
        original_replay_status=original['original_replay'],
        candidate_identity=row['candidate_identity'],candidate_mode=row['candidate_mode'],
        corrective_hypothesis=ACTION[row['candidate_mode']],
        original_witness_status=row['original_witness_status'],
        candidate_replay_statuses=tuple(row['original_replay_statuses']),
        checked_trace_ids=tuple(x['trace_id'] for x in checks),
        checked_obligations=tuple(sorted({x['obligation_id'] for x in checks})),
        discrepancy_trace_ids=discrepant,unresolved=unresolved,decision=row['decision'])
