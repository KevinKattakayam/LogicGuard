"""Small property oracle over atomic operation observations; no reference-model import.

These checks are independently coded, but their contract values and author interpretation
are shared with the main verifier. Absence of a violation is not a correctness proof.
"""
from __future__ import annotations
from dataclasses import dataclass
from backend.app.contracts.models import Observation, TransitionContract, TypedOperation, Status

PROPERTY_SOURCE = {
    'ACTIVE_APPROVAL_BOUND': 'approved pending clause ACTIVE_POLICY and policy approval_limit_minor',
    'NO_RETRY_FINANCIAL_CHANGE': 'completed clause SETTLED_AND_IDEMPOTENT; NO_DUPLICATE_PAYOUT',
    'PAID_LEDGER_CONSISTENCY': 'NO_DUPLICATE_PAYOUT and settled financial effect',
    'HISTORICAL_SETTLEMENT_PRESERVED': 'SETTLED_PRESERVED',
    'ACCOUNT_OWNERSHIP': 'supported account_ownership obligation; author review remains required',
    'ACTIVE_ACCOUNT_CAP': 'aggregate clause ACTIVE_CAP_NEW_PAYOUTS; ACTIVE_CAP',
}

@dataclass(frozen=True)
class PropertyAssessment:
    status: str
    violations: tuple[str, ...]
    unresolved: tuple[str, ...]
    checked_operations: int


def check_properties(contract: TransitionContract, operations: tuple[TypedOperation, ...],
                     observations: tuple[Observation, ...]) -> PropertyAssessment:
    if not observations or len(operations) != len(observations) or len(operations) > 20:
        return PropertyAssessment('UNRESOLVED', (), ('missing or over-bound atomic observations',), 0)
    violations: set[str] = set()
    prior: Observation | None = None
    active = contract.old_policy.version
    policies = {contract.old_policy.version: contract.old_policy,
                contract.new_policy.version: contract.new_policy}
    for index, (op, obs) in enumerate(zip(operations, observations)):
        if obs.operation_id != op.operation_id or obs.active_policy not in policies:
            return PropertyAssessment('UNRESOLVED', (), (f'operation {index} identity/policy observation invalid',), index)
        if op.kind == 'ACTIVATE' and obs.accepted:
            active = contract.new_policy.version
        if obs.active_policy != active:
            return PropertyAssessment('UNRESOLVED', (), (f'operation {index} policy visibility inconsistent',), index)
        before_records = {r.refund_id:r for r in prior.records} if prior else {}
        before_ledger = {row[0]:row for row in prior.ledger} if prior else {}
        after_ledger = {row[0]:row for row in obs.ledger}
        if len(after_ledger) != len(obs.ledger):
            violations.add('PAID_LEDGER_CONSISTENCY')
        for row in obs.ledger:
            rec = next((r for r in obs.records if r.refund_id == row[0]), None)
            if rec is None or rec.status != Status.PAID or rec.account_id != row[1] or rec.amount_minor != row[2]:
                violations.add('PAID_LEDGER_CONSISTENCY')
        for rec in obs.records:
            if rec.status == Status.PAID and after_ledger.get(rec.refund_id) != (rec.refund_id,rec.account_id,rec.amount_minor):
                violations.add('PAID_LEDGER_CONSISTENCY')
        if any(after_ledger.get(refund) != row for refund,row in before_ledger.items()):
            violations.add('HISTORICAL_SETTLEMENT_PRESERVED')
        if op.kind == 'RETRY' and op.refund_id in before_records and before_records[op.refund_id].status == Status.PAID:
            if prior is not None and obs.ledger != prior.ledger:
                violations.add('NO_RETRY_FINANCIAL_CHANGE')
        previous = before_records.get(op.refund_id)
        if previous and op.kind in ('APPROVE','REJECT','DISBURSE','RETRY') and previous.account_id != op.account_id and obs.accepted:
            violations.add('ACCOUNT_OWNERSHIP')
        if op.kind == 'APPROVE' and obs.accepted and contract.rule('pending') == 'ACTIVE_POLICY' and previous:
            if previous.amount_minor > policies[active].approval_limit_minor:
                violations.add('ACTIVE_APPROVAL_BOUND')
        if op.kind in ('DISBURSE','RETRY') and obs.accepted:
            after = next((r for r in obs.records if r.refund_id == op.refund_id), None)
            if after and after_ledger.get(op.refund_id) and op.refund_id not in before_ledger:
                total = sum(row[2] for row in obs.ledger if row[1] == after.account_id)
                if total > policies[active].aggregate_cap_minor:
                    violations.add('ACTIVE_ACCOUNT_CAP')
        prior = obs
    return PropertyAssessment('VIOLATED' if violations else 'SATISFIED',tuple(sorted(violations)),(),len(operations))
