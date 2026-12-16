"""Integer-only numerical construction under explicit assumptions."""
from dataclasses import dataclass
from backend.app.contracts.models import TransitionContract


def boundary_values(contract: TransitionContract) -> tuple[int, ...]:
    limits = (contract.old_policy.approval_limit_minor, contract.new_policy.approval_limit_minor,
              contract.old_policy.aggregate_cap_minor, contract.new_policy.aggregate_cap_minor)
    values = {1}
    for value in limits:
        values.update((value - 1, value, value + 1))
    a, b = sorted((contract.old_policy.approval_limit_minor, contract.new_policy.approval_limit_minor))
    if a < b:
        values.add((a + b) // 2)
    return tuple(sorted(v for v in values if v > 0))


@dataclass(frozen=True)
class AggregateConstruction:
    status: str
    amounts: tuple[int, ...]
    minimum_transactions: int
    reason: str


def aggregate_crossing(cap: int, limit: int, settled: int = 0,
                       max_records: int = 20, max_operations: int = 30) -> AggregateConstruction:
    if cap <= 0 or limit <= 0 or settled < 0:
        raise ValueError("positive cap and limit, nonnegative settled required")
    remaining = cap - settled
    if remaining < 0:
        return AggregateConstruction("READY", (1,), 1, "historical ledger already exceeds cap; any new payout denied")
    k = (remaining + 1 + limit - 1) // limit
    if k > max_records or 3 * k > max_operations:
        return AggregateConstruction("UNRESOLVED", (), k, "record or operation budget insufficient")
    amounts = (limit,) * (k - 1) + (remaining + 1 - limit * (k - 1),)
    assert all(0 < x <= limit for x in amounts) and sum(amounts) == remaining + 1
    return AggregateConstruction("READY", amounts, k, "minimal transaction count under empty new-record assumption")
