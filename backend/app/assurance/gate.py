"""Deterministic bounded PASS/HOLD/BLOCK assurance gate."""
from dataclasses import dataclass
from typing import Callable
from backend.app.contracts.models import TransitionContract
from backend.app.contracts.validation import diagnose as validate_contract
from backend.app.planner.synthesis import synthesize, Plan
from backend.app.verification.engine import RunResult, execute
from .replay import ReplayReport, confirm

REQUIRED = {
    "pending": ("transition", "below", "exact", "plus_one"),
    "prior_approval": ("payment",), "retry": ("retry",), "rejected": ("terminal",),
    "aggregate": ("cap_crossing",), "settled": ("historical_ledger",),
    "ownership": ("cross_account", "multiple_accounts"),
    "authorization": ("unauthorized",), "positive_amount": ("zero", "negative"),
}


@dataclass(frozen=True)
class CoverageEntry:
    obligation: str
    subcase: str
    status: str
    trace_ids: tuple[str, ...]
    reason: str
    history: tuple[str, ...] = ()


@dataclass(frozen=True)
class GateReport:
    decision: str
    reason_codes: tuple[str, ...]
    contract_hash: str
    candidate_id: str
    fixture_id: str
    satisfied: tuple[CoverageEntry, ...]
    unresolved: tuple[CoverageEntry, ...]
    inapplicable: tuple[CoverageEntry, ...]
    blocking: tuple[str, ...]
    planned_traces: int
    executed_traces: int
    replay_executions: int
    operation_budget: int
    evidence_complete: bool
    scope: str = "bounded synthetic refund transition verification"


def targeted(contract: TransitionContract, plan: Plan) -> tuple[str, ...]:
    name=plan.obligation_id.rsplit(":",1)[-1]
    if name == "pending":
        amount=next(op.amount_minor for op in plan.operations if op.kind=="CREATE")
        limit=(contract.new_policy.approval_limit_minor if contract.rule("pending")=="ACTIVE_POLICY"
               else contract.old_policy.approval_limit_minor)
        relative="below" if amount<limit else "exact" if amount==limit else "plus_one"
        return ("transition",relative)
    if name == "ownership":
        return ("cross_account","multiple_accounts") if sum(op.kind=="CREATE" for op in plan.operations)>1 else ("cross_account",)
    if name == "positive_amount":
        amount=next(op.amount_minor for op in plan.operations if op.kind=="CREATE" and op.amount_minor<=0)
        return ("zero",) if amount==0 else ("negative",)
    return REQUIRED[name]


def exercised_subcase(plan: Plan, result: RunResult, subcase: str) -> bool:
    """Coverage needs the claimed business boundary, not just a plan label."""
    if subcase != 'cap_crossing':
        return True
    if result.status != 'COMPLETE' or not result.expected:
        return False
    final = result.expected[-1]
    if plan.operations[-1].kind != 'DISBURSE' or final.reason != 'AGGREGATE_CAP':
        return False
    return any(obs.accepted and obs.reason == 'PAID'
               for obs in result.expected[:plan.activation_index])


def decide(contract: TransitionContract, candidate_id: str, *, trace_budget: int = 100,
           operation_budget: int = 1000, replay_confirmations: int = 2,
           supplied_contract_hash: str | None = None,
           supplied_candidate_id: str | None = None,
           should_stop: Callable[[], bool] | None = None) -> tuple[GateReport, tuple[tuple[Plan,RunResult,ReplayReport | None],...]]:
    if trace_budget < 0 or operation_budget < 0:
        raise ValueError("negative budget")
    errors=validate_contract(contract)
    identity_error=(supplied_contract_hash is not None and supplied_contract_hash!=contract.authority_hash()) or \
                   (supplied_candidate_id is not None and supplied_candidate_id!=candidate_id)
    if errors or identity_error or not candidate_id:
        reasons=tuple(sorted({e.rule_id for e in errors} | ({"EVIDENCE_IDENTITY_MISMATCH"} if identity_error else set()) |
                             ({"MISSING_CANDIDATE_ID"} if not candidate_id else set())))
        return GateReport("HOLD",reasons,contract.authority_hash(),candidate_id,contract.fixture_id,
            (),(),(),(),0,0,0,operation_budget,False),()
    plans=synthesize(contract)
    states={(name,case):("NOT_PLANNED",(),"no valid executed evidence") for name,cases in REQUIRED.items() for case in cases}
    for plan in plans:
        for subcase in targeted(contract,plan):
            key=(plan.obligation_id.rsplit(":",1)[-1],subcase)
            states[key]=("PLANNED",(),"planned but not executed")
    if ("pending","below") in states and (contract.new_policy.approval_limit_minor if contract.rule("pending")=="ACTIVE_POLICY" else contract.old_policy.approval_limit_minor)==1:
        states[("pending","below")]=("INAPPLICABLE",(),"no positive integer minor unit below governing limit 1")
    records=[];remaining=operation_budget;replays=0;blocking=[]
    for plan in plans[:trace_budget]:
        if should_stop and should_stop():
            from backend.app.verification.engine import RunAborted
            raise RunAborted("synthetic run cancelled or deadline exceeded")
        if len(plan.operations)>remaining:
            continue
        remaining-=len(plan.operations)
        result=execute(contract,plan,None if candidate_id=="correct" else candidate_id,
                       should_stop=should_stop)
        replay=None
        for subcase in targeted(contract,plan):
            key=(plan.obligation_id.rsplit(":",1)[-1],subcase)
            previous=states[key]
            if result.status=="COMPLETE" and not exercised_subcase(plan,result,subcase):
                if previous[0] not in ("SATISFIED","VIOLATED"):
                    states[key]=("UNRESOLVED",previous[1]+(plan.trace_id,),"claimed boundary not exercised")
            elif result.status!="COMPLETE":
                if previous[0] not in ("SATISFIED","VIOLATED"):
                    state="INCOMPATIBLE" if result.status=="INCOMPATIBLE_EXECUTION" else "UNRESOLVED"
                    states[key]=(state,previous[1]+(plan.trace_id,),result.status)
            elif result.discrepancies:
                if replay is None:
                    replay=confirm(contract,plan,candidate_id,result,replay_confirmations,replay_confirmations,
                                   should_stop=should_stop)
                    replays+=len(replay.attempts)
                if replay.status=="CONFIRMED":
                    states[key]=("VIOLATED",previous[1]+(plan.trace_id,),"confirmed semantic discrepancy")
                    blocking.append(replay.target_fingerprint)
                elif previous[0] not in ("SATISFIED","VIOLATED"):
                    states[key]=("UNRESOLVED",previous[1]+(plan.trace_id,),replay.status)
            elif previous[0] not in ("VIOLATED",):
                states[key]=("SATISFIED",previous[1]+(plan.trace_id,),"complete matching semantic observations")
        records.append((plan,result,replay))
    def entry(name,case):
        state,traces,reason=states[(name,case)]
        history=("NOT_PLANNED",) if state=="NOT_PLANNED" else ("NOT_PLANNED","INAPPLICABLE") if state=="INAPPLICABLE" else \
                ("NOT_PLANNED","PLANNED") if state=="PLANNED" else \
                ("NOT_PLANNED","PLANNED","EXECUTED",state)
        return CoverageEntry(name,case,state,traces,reason,history)
    entries=tuple(entry(name,case) for name,cases in REQUIRED.items() for case in cases)
    satisfied=tuple(e for e in entries if e.status=="SATISFIED")
    inapplicable=tuple(e for e in entries if e.status=="INAPPLICABLE")
    unresolved=tuple(e for e in entries if e.status not in ("SATISFIED","INAPPLICABLE","VIOLATED"))
    if blocking:
        decision,reasons="BLOCK",("CONFIRMED_SEMANTIC_VIOLATION",)
    elif unresolved or any(e.status=="VIOLATED" for e in entries):
        decision,reasons="HOLD",("REQUIRED_EVIDENCE_INCOMPLETE",)
    else:
        decision,reasons="PASS",("BOUNDED_OBLIGATIONS_SATISFIED",)
    return GateReport(decision,reasons,contract.authority_hash(),candidate_id,contract.fixture_id,
        satisfied,unresolved,inapplicable,tuple(sorted(set(blocking))),len(plans),len(records),replays,
        operation_budget,not unresolved),tuple(records)
