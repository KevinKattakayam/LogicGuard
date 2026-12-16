"""Contract-scoped semantic change and obligation compilation."""
from dataclasses import dataclass
from backend.app.contracts.models import TransitionContract
from backend.app.contracts.validation import require_authority


@dataclass(frozen=True)
class Change:
    field: str
    old: object
    new: object
    direction: str
    affected_states: tuple[str, ...]
    review_required: bool = False


@dataclass(frozen=True)
class Obligation:
    id: str
    rule_ids: tuple[str, ...]
    fields: tuple[str, ...]
    target: str
    operations: tuple[str, ...]
    expected_effect: str
    boundaries: tuple[str, ...]
    mandatory: bool
    reason: str
    contract_hash: str
    status: str = "UNRESOLVED"


def analyze(contract: TransitionContract) -> tuple[Change, ...]:
    require_authority(contract)
    out = []
    for name, states in (("approval_limit_minor", ("PENDING", "APPROVED")),
                         ("aggregate_cap_minor", ("APPROVED", "PAID"))):
        old, new = getattr(contract.old_policy, name), getattr(contract.new_policy, name)
        out.append(Change(name, old, new, "INCREASE" if new > old else "DECREASE" if new < old else "UNCHANGED", states))
    old_roles, new_roles = contract.old_policy.approver_roles, contract.new_policy.approver_roles
    out.append(Change("approver_roles", old_roles, new_roles, "CHANGED" if old_roles != new_roles else "UNCHANGED", ("PENDING",), old_roles != new_roles))
    for subject in ("pending", "approved", "completed", "rejected", "aggregate"):
        out.append(Change(f"transition.{subject}", None, contract.rule(subject), "DECLARED", (subject.upper(),)))
    return tuple(out)


SPECS = (
    ("pending", ("pending",), ("approval_limit_minor",), "PENDING", ("APPROVE",), "approval decision and governing policy", ("old", "new", "between"), True),
    ("prior_approval", ("approved",), ("approval_limit_minor",), "APPROVED", ("DISBURSE",), "payment eligibility", ("between",), True),
    ("retry", ("completed", "NO_DUPLICATE_PAYOUT"), (), "PAID", ("RETRY",), "no second payout", (), True),
    ("rejected", ("rejected", "REJECTED_TERMINAL"), (), "REJECTED", ("APPROVE",), "rejection remains terminal", (), True),
    ("aggregate", ("aggregate", "ACTIVE_CAP"), ("aggregate_cap_minor",), "APPROVED+PAID", ("DISBURSE",), "new payout respects active cap", ("remaining", "plus_one"), True),
    ("settled", ("completed", "SETTLED_PRESERVED"), ("aggregate_cap_minor",), "PAID", ("OBSERVE",), "historical payout persists", (), True),
    ("ownership", ("account_ownership",), (), "PENDING", ("APPROVE",), "other account denied", (), True),
    ("authorization", ("authorization",), ("approver_roles",), "PENDING", ("APPROVE",), "unauthorized role denied", (), True),
    ("positive_amount", ("positive_amount",), (), "EMPTY", ("CREATE",), "nonpositive amount denied", ("zero", "minus_one"), True),
)


def compile_obligations(contract: TransitionContract) -> tuple[Obligation, ...]:
    changes = analyze(contract)
    changed = {x.field for x in changes if x.direction not in ("UNCHANGED", "DECLARED")}
    return tuple(Obligation(id=f"{contract.authority_hash()[:12]}:{name}", rule_ids=rules,
        fields=fields, target=target, operations=ops, expected_effect=effect, boundaries=bounds,
        mandatory=mandatory, reason="changed field" if changed.intersection(fields) else "unchanged protected behaviour",
        contract_hash=contract.authority_hash()) for name, rules, fields, target, ops, effect, bounds, mandatory in SPECS)
