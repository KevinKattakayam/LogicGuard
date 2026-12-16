"""Contract directed interior activation traces."""
from dataclasses import dataclass
from hashlib import sha256
import json
from backend.app.contracts.models import TransitionContract, TypedOperation
from backend.app.reference.model import ReferenceModel
from .analysis import compile_obligations
from .boundaries import boundary_values, aggregate_crossing
from .reachability import find_prefix


@dataclass(frozen=True)
class Plan:
    trace_id: str
    obligation_id: str
    operations: tuple[TypedOperation, ...]
    activation_index: int
    reason: str
    status: str = "READY"


def make_plan(contract, name, specs, cut, reason):
    operations = tuple(TypedOperation(kind=kind, operation_id=f"{name}-{i}", refund_id=refund,
        account_id=account, amount_minor=amount, actor_role=role) for i, (kind, refund, account, amount, role) in enumerate(specs))
    assert operations[cut].kind == "ACTIVATE" and 0 < cut < len(operations) - 1
    return Plan(sha256(json.dumps([x.model_dump() for x in operations], sort_keys=True).encode()).hexdigest()[:16],
                next(o.id for o in compile_obligations(contract) if o.id.endswith(':'+name)), operations, cut, reason)


def synthesize(contract: TransitionContract) -> tuple[Plan, ...]:
    obs = compile_obligations(contract)  # validates authority
    old, new = contract.old_policy, contract.new_policy
    between = (min(old.approval_limit_minor, new.approval_limit_minor) + 1)
    boundary = between if old.approval_limit_minor != new.approval_limit_minor else old.approval_limit_minor
    amount = min(boundary, old.approval_limit_minor) if contract.rule("pending") == "CREATION_POLICY" else boundary
    # Active-policy increases need a pending amount above old limit, created before activation.
    candidates = []
    def add(name, specs, cut, reason):
        if len(specs) <= contract.max_actions:
            if name in ("pending", "prior_approval", "retry", "rejected"):
                from backend.app.contracts.models import Status
                target = {"pending": Status.PENDING, "prior_approval": Status.APPROVED,
                          "retry": Status.PAID, "rejected": Status.REJECTED}[name]
                first_amount = specs[0][3]
                found = find_prefix(contract,
                    lambda m: "r1" in m.records and m.records["r1"].status == target and
                              m.records["r1"].amount_minor == first_amount,
                    depth=cut, max_states=1000, amounts=(first_amount,), accounts=("a1",))
                if found.status != "REACHED":
                    return
            plan = make_plan(contract, name, specs, cut, reason)
            model = ReferenceModel(contract)
            for op in plan.operations:
                model.apply(op)
            candidates.append(plan)
    A = ("ACTIVATE", "sys", "a1", None, None)
    create = lambda r, a, x: ("CREATE", r, a, x, None)
    approve = lambda r, a, role="approver": ("APPROVE", r, a, None, role)
    pay = lambda r, a: ("DISBURSE", r, a, None, None)
    add("pending", [create("r1", "a1", amount), A, approve("r1", "a1", old.approver_roles[0])], 1,
        "pending record crosses activation before approval")
    governing_limit = new.approval_limit_minor if contract.rule("pending") == "ACTIVE_POLICY" else old.approval_limit_minor
    for label, value in (("below", governing_limit-1), ("exact", governing_limit), ("plus_one", governing_limit+1)):
        if value > 0 and value != amount:
            add("pending", [create("r1", "a1", value), A,
                            approve("r1", "a1", new.approver_roles[0])], 1,
                f"pending {label} governing approval limit")
    prior_amount = min(old.approval_limit_minor, max(1, new.approval_limit_minor + 1))
    add("prior_approval", [create("r1", "a1", prior_amount), approve("r1", "a1", old.approver_roles[0]), A, pay("r1", "a1")], 2,
        "approved record crosses activation before payment")
    paid_amount = min(old.approval_limit_minor, old.aggregate_cap_minor)
    paid_prefix = [create("r1", "a1", paid_amount), approve("r1", "a1", old.approver_roles[0]), pay("r1", "a1")]
    add("retry", paid_prefix + [A, ("RETRY", "r1", "a1", None, None)], 3, "paid retry after activation")
    add("settled", paid_prefix + [A, ("OBSERVE", "r1", "a1", None, None)], 3, "settled ledger remains after activation")
    add("rejected", [create("r1", "a1", 1), ("REJECT", "r1", "a1", None, old.approver_roles[0]), A,
                     approve("r1", "a1", new.approver_roles[0])], 2, "terminal rejection crosses activation")
    add("ownership", [create("r1", "a1", 1), A, approve("r1", "a2", new.approver_roles[0])], 1, "cross-account approval probe")
    add("ownership", [create("r1", "a1", 1), create("r2", "a2", 1), A,
                      approve("r1", "a2", new.approver_roles[0])], 2,
        "multiple accounts remain isolated")
    add("authorization", [create("r1", "a1", 1), A, approve("r1", "a1", "unauthorized")], 1, "unauthorized approval probe")
    if old.approver_roles != new.approver_roles:
        add("authorization", [create("r1", "a1", 1), A,
                              approve("r1", "a1", new.approver_roles[0])], 1,
            "newly authorized role after activation")
    add("positive_amount", [create("r1", "a1", 1), A, create("r2", "a1", 0)], 1, "nonpositive amount probe")
    add("positive_amount", [create("r1", "a1", 1), A, create("r2", "a1", -1)], 1, "negative amount probe")
    # Cap reduction: settle under old policy, then attempt a new payout under new cap.
    # Cap increase: fill the old cap before activation, then attempt one more payout.
    cap_target = min(old.aggregate_cap_minor, new.aggregate_cap_minor)
    n = (cap_target + old.approval_limit_minor - 1) // old.approval_limit_minor
    crossing = aggregate_crossing(new.aggregate_cap_minor, new.approval_limit_minor,
        settled=cap_target, max_records=max(0, contract.max_records-n),
        max_operations=max(0, contract.max_actions-3*n-1))
    if crossing.status == 'READY':
        specs = []
        remaining = cap_target
        for i in range(n):
            x = min(old.approval_limit_minor, remaining)
            r = f"r{i+1}"
            specs += [create(r, "a1", x), approve(r, "a1", old.approver_roles[0]), pay(r, "a1")]
            remaining -= x
        specs += [A]
        for j, after in enumerate(crossing.amounts, start=n+1):
            r = f"r{j}"
            specs += [create(r, "a1", after), approve(r, "a1", new.approver_roles[0]), pay(r, "a1")]
        add("aggregate", specs, 3*n, "historical payout plus one-minor-unit crossing of active cap")
    return tuple(candidates)
