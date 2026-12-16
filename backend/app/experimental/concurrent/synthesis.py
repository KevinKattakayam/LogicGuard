"""Contract-derived two-client aggregate competition; integer minor units only."""
from dataclasses import dataclass
from backend.app.contracts.models import TransitionContract, TypedOperation
from backend.app.contracts.validation import require_authority
from backend.app.reference.model import ReferenceModel
from .models import ConcurrentObligation


@dataclass(frozen=True)
class Scenario:
    obligation: ConcurrentObligation
    setup: tuple[TypedOperation, ...]
    competing: tuple[TypedOperation, TypedOperation] | None
    settled_minor: int
    remaining_minor: int
    reason: str


def compile_obligations(contract: TransitionContract) -> tuple[ConcurrentObligation, ...]:
    require_authority(contract)
    prefix = contract.authority_hash()[:12]
    specs = (
        ('capacity_competition', ('aggregate', 'ACTIVE_CAP'), 'same-account payout ledger and active cap',
         'two approved refunds and remaining capacity R', ('DISBURSE', 'DISBURSE'),
         'after activation', '0<a,b<=R; a,b individually eligible; a+b>R',
         'at most one competing payout may succeed', ('ACTIVE_CAP', 'NO_DUPLICATE_PAYOUT')),
        ('same_refund_retry', ('completed', 'NO_DUPLICATE_PAYOUT'), 'refund status and payout identity',
         'one approved refund', ('DISBURSE', 'RETRY'), 'either side of activation',
         'approved amount within active policy', 'exactly one payout', ('NO_DUPLICATE_PAYOUT',)),
        ('approval_activation', ('pending',), 'active policy and pending refund',
         'pending refund near old/new limit', ('APPROVE', 'ACTIVATE'), 'overlap',
         'old/new approval thresholds', 'one legal activation order explains approval', ('ACTIVE_CAP',)),
        ('payment_activation', ('approved', 'aggregate'), 'active policy and approved refund',
         'approved refund near changed threshold', ('DISBURSE', 'ACTIVATE'), 'overlap',
         'old/new cap and approval threshold', 'one legal activation order explains payment', ('ACTIVE_CAP',)),
        ('payment_ledger_mutation', ('aggregate',), 'shared account payout ledger',
         'two approved refunds', ('DISBURSE', 'DISBURSE'), 'activation already complete',
         'remaining cap determines eligibility', 'ledger cannot exceed active cap', ('ACTIVE_CAP',)),
        ('independent_accounts', ('aggregate', 'account_ownership'), 'account-keyed ledger isolation',
         'approved refunds in distinct accounts', ('DISBURSE', 'DISBURSE'), 'after activation',
         'each account within its cap', 'independent balances remain isolated', ('ACTIVE_CAP',)),
    )
    return tuple(ConcurrentObligation(obligation_id=f'{prefix}:concurrent:{name}', related_rules=rules,
        dependency=dependency, initial_state=state, operations=ops,
        activation_relationship=activation, numerical_constraints=numeric,
        allowed_outcomes=outcome, invariants=invariants,
        applicability='READY' if name == 'capacity_competition' else 'UNRESOLVED',
        reason='bounded generator implemented' if name == 'capacity_competition' else
        'contract dependency identified; controlled scenario not yet implemented')
        for name, rules, dependency, state, ops, activation, numeric, outcome, invariants in specs)


def synthesize_capacity_competition(contract: TransitionContract) -> Scenario:
    obligation = compile_obligations(contract)[0]
    old, new = contract.old_policy, contract.new_policy
    cap, limit = new.aggregate_cap_minor, new.approval_limit_minor
    # Prefer an old, settled balance that leaves one new-policy approval limit.
    target_settled = max(0, cap - min(cap, limit))
    candidates = (target_settled, 0) if target_settled else (0,)
    for settled in candidates:
        if settled > old.aggregate_cap_minor:
            continue
        parts = []
        left = settled
        while left:
            piece = min(left, old.approval_limit_minor)
            parts.append(piece)
            left -= piece
            if len(parts) > contract.max_records - 2:
                break
        if left:
            continue
        remaining = cap - settled
        if remaining <= 0:
            continue
        a = min(limit, remaining)
        b = remaining - a + 1
        if not (0 < a <= limit and 0 < b <= min(limit, remaining) and a + b > remaining):
            continue
        def op(kind, ident, refund, account='account-a', amount=None, role=None):
            return TypedOperation(kind=kind, operation_id=ident, refund_id=refund,
                                  account_id=account, amount_minor=amount, actor_role=role)
        setup = []
        for i, amount in enumerate(parts):
            refund = f'historical-{i}'
            setup.extend((op('CREATE', f'create-h{i}', refund, amount=amount),
                          op('APPROVE', f'approve-h{i}', refund, role=old.approver_roles[0]),
                          op('DISBURSE', f'pay-h{i}', refund)))
        setup.append(op('ACTIVATE', 'activate', 'policy'))
        for i, amount in enumerate((a, b)):
            refund = f'compete-{i}'
            setup.extend((op('CREATE', f'create-c{i}', refund, amount=amount),
                          op('APPROVE', f'approve-c{i}', refund, role=new.approver_roles[0])))
        competing = (op('DISBURSE', 'pay-c0', 'compete-0'),
                     op('DISBURSE', 'pay-c1', 'compete-1'))
        if len(setup) + 3 > contract.max_actions or len(parts) + 2 > contract.max_records:
            continue
        oracle = ReferenceModel(contract)
        if not all(oracle.apply(item).accepted for item in setup):
            continue
        # Independently validate each candidate payout against the same initial state.
        if any(not _individually_eligible(contract, tuple(setup), item) for item in competing):
            continue
        return Scenario(obligation, tuple(setup), competing, settled, remaining,
                        'reference-validated old settlement and two individually eligible active-policy payouts')
    unresolved = obligation.model_copy(update={'applicability':'UNRESOLVED',
        'reason':'no reachable two-payout crossing found within approved limits and action bounds'})
    return Scenario(unresolved, (), None, 0, cap, unresolved.reason)


def _individually_eligible(contract, setup, payment):
    model = ReferenceModel(contract)
    for item in setup:
        model.apply(item)
    return model.apply(payment).accepted
