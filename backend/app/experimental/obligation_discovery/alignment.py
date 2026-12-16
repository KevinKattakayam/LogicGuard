"""Experimental translation check for a deliberately small English fragment.

This module does not parse unrestricted requirements or grant release authority.
Unknown constructions abstain. Its source recognizers are independent of the
model-declared semantic_case and are limited to the patterns documented below.
"""
from dataclasses import dataclass
import re

from backend.app.contracts.models import TransitionContract
from backend.app.intent.models import ChangeRequest
from .models import ObligationProposal


@dataclass(frozen=True)
class SourceFrame:
    actor: str | None
    operation: str | None
    target: str | None
    ownership: str | None
    precondition: str | None
    transition: str | None
    expected_effect: str | None
    prohibited_effect: str | None
    policy_version: str | None
    evidence: str
    unresolved: str | None = None


@dataclass(frozen=True)
class AlignmentResult:
    code: str
    reason: str
    frame: SourceFrame
    experimental: bool = True
    signed_release_authority: bool = False


def _has(text: str, pattern: str) -> bool:
    return re.search(pattern, text, re.IGNORECASE) is not None


def parse_source(text: str) -> SourceFrame:
    """Parse only supported role/effect constructions; abstain on other prose."""
    normalized = ' '.join(text.strip().split()).rstrip('.')
    lower = normalized.lower()
    base = dict(actor=None, operation=None, target=None, ownership=None,
                precondition=None, transition=None, expected_effect=None,
                prohibited_effect=None, policy_version=None, evidence=text,
                unresolved=None)
    if _has(lower, r'\b(transfer|move)\s+(funds|money|the approved refund amount)\b') and \
       _has(lower, r'\b(between accounts|from account\s+\w+\s+to account\s+\w+)\b'):
        return SourceFrame(**(base | dict(actor='ACCOUNT', operation='TRANSFER_VALUE',
            target='ACCOUNT_BALANCE', ownership='CROSS',
            precondition='APPROVED' if 'approv' in lower else None,
            expected_effect='TRANSFER_VALUE')))
    if 'reviewer' in lower and _has(lower, r'\b(disburse|pay|settle)\b'):
        return SourceFrame(**(base | dict(actor='REVIEWER', operation='DISBURSE',
            target='REFUND', unresolved='actor role is not a payer account')))
    if _has(lower, r'\b(should be handled|might need)\b'):
        reason = 'suggested new signoff lacks an approved requirement' if 'signoff' in lower else 'no determinate business effect'
        return SourceFrame(**(base | dict(unresolved=reason)))
    if _has(lower, r'\b(page header|should be blue)\b'):
        return SourceFrame(**(base | dict(unresolved='source concerns display, not a business operation')))
    if _has(lower, r'\b(retry|retries)\b') and _has(lower, r'\b(second payout|duplicate payout)\b'):
        return SourceFrame(**(base | dict(actor='ACCOUNT', operation='RETRY', target='REFUND',
            precondition='PAID', prohibited_effect='DUPLICATE_PAYOUT')))
    if _has(lower, r'\b(reject|rejected)\b') and _has(lower, r'\b(refund|payout)\b'):
        state = 'PENDING' if 'pending' in lower else 'PAID' if _has(lower, r'\b(paid|settled)\b') else None
        if state is None:
            return SourceFrame(**(base | dict(unresolved='reject precondition unspecified')))
        reverse = _has(lower, r'\b(reverse the payout)\b')
        preserve = _has(lower, r'\b(preserve the payout|payout must remain)\b')
        return SourceFrame(**(base | dict(actor='REVIEWER', operation='REJECT',
            target='REFUND', precondition=state, transition='REJECT_AFTER_'+state,
            expected_effect='REVERSE_PAYOUT' if reverse else None,
            prohibited_effect='REVERSE_PAYOUT' if preserve else None)))
    if _has(lower, r'\b(refund|payment request)\b') and _has(lower, r'\b(pay|paid|payment|settle|disburse|disbursed)\b'):
        cross = _has(lower, r'\b(another account|different account|other account|account b)\b')
        owner_same = _has(lower, r'\baccount a must not pay it\b')
        if not cross and not owner_same:
            return SourceFrame(**(base | dict(unresolved='account ownership relationship unspecified')))
        allow = _has(lower, r'\b(may settle|may pay|can settle|can pay)\b')
        prohibit = _has(lower, r'\b(must not|cannot)\b')
        if not allow and not prohibit:
            return SourceFrame(**(base | dict(unresolved='payment permission unspecified')))
        return SourceFrame(**(base | dict(actor='ACCOUNT', operation='DISBURSE',
            target='REFUND', ownership='SAME' if owner_same else 'CROSS',
            precondition='APPROVED' if 'approved refund' in lower else None,
            expected_effect='ALLOW_PAYMENT' if allow else None,
            prohibited_effect='CROSS_ACCOUNT_PAYMENT' if prohibit else None)))
    return SourceFrame(**(base | dict(unresolved='outside controlled-English fragment')))


def align_proposal(request: ChangeRequest, contract: TransitionContract,
                   proposal: ObligationProposal) -> AlignmentResult:
    """Compare an independently parsed source frame with a typed proposal.

    Source span integrity is rechecked here; reachability remains the existing
    admission pipeline's responsibility. Unknown source meaning is unresolved.
    """
    del contract  # Approved clause validation remains in deterministic admission.
    try:
        for span in proposal.evidence:
            request.verify_span(span)
    except ValueError:
        frame = SourceFrame(None,None,None,None,None,None,None,None,None,'', 'invalid source span')
        return AlignmentResult('UNRESOLVED_SOURCE','exact source span invalid',frame)
    frame = parse_source(' '.join(span.quote for span in proposal.evidence))
    if frame.unresolved:
        code = ('UNRESOLVED_ACTOR' if frame.actor == 'REVIEWER' and frame.operation == 'DISBURSE'
                else 'UNRESOLVED_MISSING_REQUIREMENT' if 'signoff' in frame.unresolved
                else 'UNRESOLVED_IRRELEVANT' if 'display' in frame.unresolved
                else 'UNRESOLVED_AMBIGUOUS')
        return AlignmentResult(code,frame.unresolved,frame)
    if frame.operation not in proposal.operation_types:
        return AlignmentResult('MISMATCH_OPERATION','source operation differs from proposal operation',frame)
    if frame.operation in ('REJECT','RETRY') and frame.precondition and \
       not proposal.precondition.startswith(frame.precondition):
        return AlignmentResult('MISMATCH_TRANSITION','source lifecycle state differs from proposal precondition',frame)
    if frame.ownership and frame.operation == 'DISBURSE' and frame.ownership != proposal.account_relationship:
        return AlignmentResult('MISMATCH_OWNERSHIP','source owner/payer relation differs',frame)
    if frame.expected_effect == 'ALLOW_PAYMENT' and proposal.expected_invariant == 'ACCOUNT_OWNERSHIP':
        return AlignmentResult('MISMATCH_EFFECT','source permits an effect proposal prohibits',frame)
    if frame.expected_effect == 'REVERSE_PAYOUT' and proposal.expected_invariant == 'SETTLED_PRESERVED':
        return AlignmentResult('MISMATCH_EFFECT','source requires an effect proposal preserves',frame)
    required_invariant = {'CROSS_ACCOUNT_PAYMENT':'ACCOUNT_OWNERSHIP',
                          'DUPLICATE_PAYOUT':'NO_DUPLICATE_PAYOUT',
                          'REVERSE_PAYOUT':'SETTLED_PRESERVED'}.get(frame.prohibited_effect)
    if required_invariant and proposal.expected_invariant != required_invariant:
        return AlignmentResult('MISMATCH_EFFECT','proposed invariant does not prohibit source effect',frame)
    if frame.operation == 'REJECT' and frame.prohibited_effect != 'REVERSE_PAYOUT':
        return AlignmentResult('UNRESOLVED_AMBIGUOUS','terminal reject financial effect unspecified',frame)
    return AlignmentResult('ALIGNED','source and proposed components agree in supported fragment',frame)
