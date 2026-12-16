"""Controlled observational counterfactuals, never source-code root-cause proof."""
from dataclasses import dataclass
from time import perf_counter
from typing import Callable
from backend.app.contracts.models import TransitionContract, TypedOperation
from backend.app.planner.synthesis import Plan
from backend.app.verification.engine import RunResult, execute
from .replay import ReplayReport


@dataclass(frozen=True)
class Experiment:
    world: str
    reason: str
    status: str
    discrepancy: bool | None
    operations: int
    result: RunResult | None


@dataclass(frozen=True)
class Diagnosis:
    status: str
    supported: tuple[str, ...]
    contradicted: tuple[str, ...]
    unresolved: tuple[str, ...]
    experiments: tuple[Experiment, ...]
    additional_executions: int
    operations: int
    seconds: float
    reason: str


HYPOTHESES = ("candidate_implementation_association", "both_implementations_fail",
              "activation_boundary_association", "fixed_policy_failure",
              "historical_state_association", "policy_value_association", "provenance_mismatch")


def _fixed(plan: Plan, new: bool) -> Plan:
    base = tuple(o for o in plan.operations if o.kind != "ACTIVATE")
    if new:
        activation = TypedOperation(kind="ACTIVATE",operation_id="diagnostic-activate",
                                    refund_id="sys",account_id="a1")
        operations = (activation,)+base
        cut = 0
    else:
        operations,cut = base,-1
    return Plan(f"diagnostic-{int(new)}-{plan.trace_id}",plan.obligation_id,operations,cut,"fixed policy comparison")


def diagnose(contract: TransitionContract, plan: Plan, confirmation: ReplayReport,
             candidate_id: str, old_id: str = "correct", compatibility: dict[str,bool] | None = None,
             execution_budget: int = 4, include_old_fixed: bool = False,
             should_stop: Callable[[], bool] | None = None) -> Diagnosis:
    start=perf_counter()
    if confirmation.status != "CONFIRMED" or confirmation.candidate_id != candidate_id:
        raise ValueError("confirmed candidate evidence required")
    if execution_budget < 0:
        raise ValueError("negative budget")
    compatibility = compatibility or {}
    experiments=[Experiment("F", "confirmed candidate transition supplied", "COMPLETE", True, 0, confirmation.original)]
    results={"F":confirmation.original}
    to_run=[("E",plan,old_id,"compare old implementation on same transition"),
            ("C",_fixed(plan,False),candidate_id,"test candidate under fixed old policy"),
            ("D",_fixed(plan,True),candidate_id,"test candidate under fixed new policy")]
    if include_old_fixed:
        to_run += [("A",_fixed(plan,False),old_id,"old implementation under fixed old policy"),
                   ("B",_fixed(plan,True),old_id,"old implementation under fixed new policy")]
    used=ops=0
    for world,test_plan,implementation,why in to_run:
        if should_stop and should_stop():
            from backend.app.verification.engine import RunAborted
            raise RunAborted("synthetic run cancelled or deadline exceeded")
        if world=="D" and not include_old_fixed and "C" in results and results["C"].status=="COMPLETE" and results["C"].discrepancies:
            experiments.append(Experiment(world,"fixed-policy association already established by C","NOT_SELECTED",None,0,None))
            continue
        if not compatibility.get(world,True):
            experiments.append(Experiment(world,why,"INCOMPATIBLE",None,0,None))
            continue
        if used>=execution_budget:
            experiments.append(Experiment(world,why,"BUDGET_EXHAUSTED",None,0,None))
            continue
        fault=None if implementation=="correct" else implementation
        result=(execute(contract,test_plan,fault,should_stop=should_stop)
                if should_stop is not None else execute(contract,test_plan,fault))
        used+=1
        ops+=result.operations_executed
        status=result.status
        discrepancy=bool(result.discrepancies) if status=="COMPLETE" else None
        experiments.append(Experiment(world,why,status,discrepancy,result.operations_executed,result))
        results[world]=result
    supported=[];contradicted=[]
    def outcome(world):
        r=results.get(world)
        return None if r is None or r.status!="COMPLETE" else bool(r.discrepancies)
    e,c,d=outcome("E"),outcome("C"),outcome("D")
    if e is False:
        supported.append("candidate_implementation_association")
        contradicted.append("both_implementations_fail")
    elif e is True:
        supported.append("both_implementations_fail")
        contradicted.append("candidate_implementation_association")
    if c is False and d is False:
        supported.append("activation_boundary_association")
        contradicted.append("fixed_policy_failure")
    elif c is True or d is True:
        supported.append("fixed_policy_failure")
        contradicted.append("activation_boundary_association")
    if any("provenance" in x.affected_fields for x in confirmation.original.discrepancies):
        supported.append("provenance_mismatch")
    unresolved=tuple(x for x in HYPOTHESES if x not in supported and x not in contradicted)
    status="RESOLVED_ASSOCIATIONS" if e is not None and c is not None and d is not None else "PARTIAL"
    return Diagnosis(status,tuple(supported),tuple(contradicted),unresolved,tuple(experiments),
                     used,ops,perf_counter()-start,"controlled associations; no source-code root cause inferred")
