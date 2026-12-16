"""Bounded reproducible Phase 2 comparison. Run as python -m benchmarks.run."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from backend.app.contracts.models import (PolicySnapshot, TransitionContract, TransitionClause,
    ProtectedInvariant, PolicyChange, ContractApproval, TypedOperation)
from backend.app.planner.analysis import compile_obligations
from backend.app.planner.synthesis import synthesize, Plan
from backend.app.planner.reachability import find_prefix
from backend.app.contracts.models import Status
from backend.app.planner.scheduling import schedule
from backend.app.verification.baselines import all_interior_cuts, seeded_random_cuts, fixed_policy_traces
from backend.app.verification.engine import execute


def fixture(name, old_limit, new_limit, old_cap, new_cap, pending="ACTIVE_POLICY", approved="PRESERVE_APPROVAL"):
    old = PolicySnapshot(version=f"{name}-old", approval_limit_minor=old_limit, aggregate_cap_minor=old_cap)
    new = PolicySnapshot(version=f"{name}-new", approval_limit_minor=new_limit, aggregate_cap_minor=new_cap)
    rules = (("pending", pending), ("approved", approved), ("completed", "SETTLED_AND_IDEMPOTENT"),
             ("rejected", "TERMINAL"), ("aggregate", "ACTIVE_CAP_NEW_PAYOUTS"))
    draft = TransitionContract(contract_id=name, old_policy=old, new_policy=new,
        change=PolicyChange(from_version=old.version, to_version=new.version, activation_id=f"{name}-activation"),
        clauses=tuple(TransitionClause(subject=s, rule=r) for s,r in rules),
        invariants=tuple(ProtectedInvariant(rule_id=i) for i in
            ("NO_DUPLICATE_PAYOUT", "REJECTED_TERMINAL", "SETTLED_PRESERVED", "ACTIVE_CAP")),
        approval=ContractApproval(status="DRAFT"), fixture_id=f"{name}-empty", max_actions=40, max_records=12)
    return draft.model_copy(update={"approval": ContractApproval(status="APPROVED", approver_id="benchmark-reviewer", approved_hash=draft.authority_hash())})


CONFIGS = (
    ("development_reduction", 1000000, 500000, 2000000, 1200000, "ACTIVE_POLICY", "PRESERVE_APPROVAL"),
    ("development_increase", 500000, 1000000, 1200000, 2000000, "ACTIVE_POLICY", "RECHECK_ON_PAYMENT"),
    ("development_creation", 1000000, 500000, 2000000, 1200000, "CREATION_POLICY", "PRESERVE_APPROVAL"),
    ("held_out_reduction", 730017, 410009, 1460034, 820018, "ACTIVE_POLICY", "PRESERVE_APPROVAL"),
    ("held_out_increase", 310013, 640027, 930039, 1280054, "ACTIVE_POLICY", "PRESERVE_APPROVAL"),
    ("held_out_creation", 870031, 390007, 1740062, 780014, "CREATION_POLICY", "RECHECK_ON_PAYMENT"),
    ("irrelevant_version_change", 600011, 600011, 1500033, 1500033, "ACTIVE_POLICY", "PRESERVE_APPROVAL"),
)
FAULTS = (None, "stale_pending", "revoke_approval", "retry_reset", "reopen_rejected", "stale_cap")


def fixed_plan(contract, plan, use_new):
    base = fixed_policy_traces(contract, plan)[0]
    if use_new:
        activation = TypedOperation(kind="ACTIVATE", operation_id="fixed-activate", account_id="a1", refund_id="sys")
        ops = (activation,) + base
        cut = 0
    else:
        ops, cut = base, -1
    return Plan(f"fixed-{int(use_new)}-{plan.trace_id}", plan.obligation_id, ops, cut, "fixed policy baseline")


def method_plans(contract, directed, method, seed):
    if method == "ctdws":
        return tuple(p for p,_ in schedule(directed, True))
    if method == "ctdws_unprioritized":
        return directed
    if method == "all_interior_cuts":
        groups = [all_interior_cuts(contract,d) for d in directed]
        return tuple(group[i] for i in range(max(map(len,groups))) for group in groups if i < len(group))
    if method == "seeded_random":
        return seeded_random_cuts(contract, directed, seed, 40)
    if method == "fixed":
        return tuple(fixed_plan(contract,p,new) for p in directed for new in (False,True))
    raise ValueError(method)


def applicable(contract, fault):
    if fault is None:
        return False
    if fault == "stale_pending":
        return contract.rule("pending") == "ACTIVE_POLICY" and contract.old_policy.approval_limit_minor != contract.new_policy.approval_limit_minor
    if fault == "revoke_approval":
        return contract.rule("approved") == "PRESERVE_APPROVAL" and contract.old_policy.approval_limit_minor > contract.new_policy.approval_limit_minor
    if fault == "stale_cap":
        return contract.old_policy.aggregate_cap_minor != contract.new_policy.aggregate_cap_minor
    return True


def benchmark(trace_budget=12, operation_budget=60, seed=17):
    rows = []
    methods = ("fixed", "all_interior_cuts", "seeded_random", "ctdws_unprioritized", "ctdws")
    for cfg in CONFIGS:
        contract = fixture(*cfg)
        directed = synthesize(contract)
        search_states = sum(find_prefix(contract,
            lambda m, target=target: any(r.status == target for r in m.records.values()),
            depth=3, max_states=500, amounts=(1,), accounts=("a1",)).explored
            for target in (Status.PENDING, Status.APPROVED, Status.PAID, Status.REJECTED))
        mandatory = {o.id for o in compile_obligations(contract) if o.mandatory}
        for fault in FAULTS:
            for method in methods:
                plans = method_plans(contract, directed, method, seed)
                start = perf_counter()
                executed = business_ops = detected = 0
                exercised = set()
                discrepancy_fields = set()
                selected = []
                for plan in plans[:trace_budget]:
                    if business_ops + len(plan.operations) > operation_budget:
                        continue
                    result = execute(contract, plan, fault)
                    executed += 1
                    business_ops += result.operations_executed
                    interior = 0 < plan.activation_index < len(plan.operations)-1
                    if result.status == "COMPLETE" and interior:
                        exercised.add(plan.obligation_id)
                    if result.discrepancies:
                        detected = 1
                        discrepancy_fields.update(f for d in result.discrepancies for f in d.affected_fields)
                    selected.append({"trace_id":plan.trace_id,"obligation":plan.obligation_id,
                                     "status":result.status,"discrepancies":len(result.discrepancies)})
                rows.append({"config":cfg[0], "fault":fault or "correct", "method":method,
                    "trace_budget":trace_budget, "planned_traces":len(plans), "executed_traces":executed,
                    "operation_budget":operation_budget, "applicable_fault":applicable(contract,fault),
                    "initial_executions":business_ops, "total_executions":business_ops,
                    "business_operations":business_ops, "detected":detected,
                    "false_positive":int(fault is None and bool(detected)),
                    "mandatory_total":len(mandatory), "mandatory_exercised":len(exercised & mandatory),
                    "mandatory_satisfied":len(exercised & mandatory) if fault is None else None,
                    "unresolved":sorted(mandatory-exercised),"budget_exhausted":len(plans)>executed,
                    "wall_seconds":round(perf_counter()-start,6),"search_states_explored":search_states,
                    "affected_fields":sorted(discrepancy_fields),"traces":selected})
    return rows


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--trace-budget",type=int,default=12)
    parser.add_argument("--operation-budget",type=int,default=60)
    parser.add_argument("--seed",type=int,default=17)
    parser.add_argument("--output",type=Path,default=Path("benchmarks/raw/phase2.json"))
    args=parser.parse_args()
    if not 1 <= args.trace_budget <= 100:
        parser.error("trace budget must be 1..100")
    if not 1 <= args.operation_budget <= 10000:
        parser.error("operation budget must be 1..10000")
    rows=benchmark(args.trace_budget,args.operation_budget,args.seed)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps({"seed":args.seed,"trace_budget":args.trace_budget,
                                      "operation_budget":args.operation_budget,"rows":rows},indent=2)+"\n")
    for method in sorted({r["method"] for r in rows}):
        subset=[r for r in rows if r["method"]==method]
        print(method, "applicable_faults_detected",sum(r["detected"] for r in subset if r["applicable_fault"]),
              "of",len([r for r in subset if r["applicable_fault"]]),
              "false_positives",sum(r["false_positive"] for r in subset),
              "executed_traces",sum(r["executed_traces"] for r in subset),
              "business_operations",sum(r["business_operations"] for r in subset),
              "seconds",round(sum(r["wall_seconds"] for r in subset),3))

if __name__ == "__main__":
    main()
