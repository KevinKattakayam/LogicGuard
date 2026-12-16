"""Bounded semantic delta debugging for confirmed interior witnesses."""
from dataclasses import dataclass
from hashlib import sha256
from time import perf_counter
from typing import Callable
import json
from backend.app.contracts.models import TransitionContract, TypedOperation
from backend.app.planner.synthesis import Plan
from backend.app.planner.boundaries import boundary_values
from backend.app.verification.engine import execute
from .replay import ReplayReport, confirm


@dataclass(frozen=True)
class ReductionReport:
    status: str
    original: Plan
    reduced: Plan
    original_length: int
    reduced_length: int
    attempts: int
    accepted: int
    rejected: int
    additional_executions: int
    seconds: float
    budget_exhausted: bool
    final_replay: ReplayReport | None
    reason: str


def _plan(original: Plan, operations: tuple[TypedOperation, ...]) -> Plan | None:
    cuts = [i for i,op in enumerate(operations) if op.kind == "ACTIVATE"]
    if len(cuts) != 1 or not (0 < cuts[0] < len(operations)-1):
        return None
    payload = [op.model_dump(mode="json") for op in operations]
    trace_id = sha256(json.dumps(payload,sort_keys=True,separators=(",", ":")).encode()).hexdigest()[:16]
    return Plan(trace_id, original.obligation_id, operations, cuts[0], "semantic reduction")


def minimize(contract: TransitionContract, original: Plan, candidate_id: str,
             confirmation: ReplayReport, attempt_budget: int = 100,
             chunk_deletion: bool = True,
             should_stop: Callable[[], bool] | None = None) -> ReductionReport:
    start = perf_counter()
    if attempt_budget < 0:
        raise ValueError("negative budget")
    if confirmation.status != "CONFIRMED" or not confirmation.target_fingerprint:
        raise ValueError("only confirmed discrepancies may be minimized")
    if candidate_id != confirmation.candidate_id:
        raise ValueError("candidate identity mismatch")
    target = confirmation.target_fingerprint
    current = original
    attempts = accepted = rejected = 0
    budget_exhausted = False
    def valid(candidate: Plan | None) -> bool:
        nonlocal attempts, accepted, rejected, budget_exhausted
        if should_stop and should_stop():
            from backend.app.verification.engine import RunAborted
            raise RunAborted("synthetic run cancelled or deadline exceeded")
        if candidate is None:
            rejected += 1
            return False
        if attempts >= attempt_budget:
            budget_exhausted = True
            return False
        attempts += 1
        fault = None if candidate_id == "correct" else candidate_id
        result = (execute(contract, candidate, fault, should_stop=should_stop)
                  if should_stop is not None else execute(contract, candidate, fault))
        # Prefix must consist of valid accepted business preparation. The final
        # probe may be denied by the approved contract.
        matching = next((d for d in result.discrepancies if d.fingerprint == target),None)
        valid_prefix = (result.status == "COMPLETE" and matching is not None and
                        all(o.accepted for o in result.expected[:matching.operation_index]))
        same = bool(valid_prefix)
        if same:
            accepted += 1
            return True
        rejected += 1
        return False
    # Coarse chunk deletion, then individual deletion. Never delete activation.
    granularity = 2 if chunk_deletion else len(current.operations)
    while len(current.operations) > 3 and not budget_exhausted:
        removable = [i for i,op in enumerate(current.operations) if op.kind != "ACTIVATE"]
        chunk_size = max(1,(len(removable)+granularity-1)//granularity)
        improved = False
        for start_index in range(0,len(removable),chunk_size):
            remove = set(removable[start_index:start_index+chunk_size])
            candidate = _plan(current,tuple(op for i,op in enumerate(current.operations) if i not in remove))
            if valid(candidate):
                current = candidate
                improved = True
                granularity = 2 if chunk_deletion else len(current.operations)
                break
            if budget_exhausted:
                break
        if not improved:
            if chunk_size == 1:
                break
            granularity = min(len(removable),granularity*2)
    # Amount simplification only when full semantic fingerprint remains identical.
    for i,op in enumerate(current.operations):
        if budget_exhausted:
            break
        if op.kind != "CREATE" or op.amount_minor is None:
            continue
        for amount in boundary_values(contract):
            if amount >= op.amount_minor:
                break
            changed = list(current.operations)
            changed[i] = op.model_copy(update={"amount_minor":amount})
            candidate = _plan(current,tuple(changed))
            if valid(candidate):
                current = candidate
                break
            if budget_exhausted:
                break
    final_replay = confirm(contract,current,candidate_id,confirmations=2,execution_budget=2,
                           should_stop=should_stop)
    if final_replay.status != "CONFIRMED" or final_replay.target_fingerprint != target:
        current = original  # retain confirmed original if reduction's final check fails
        status = "UNREDUCED"
        reason = "reduced candidate failed final replay; original retained"
    elif current == original:
        status,reason = "UNREDUCED","no supported valid transformation preserved the violation"
    elif budget_exhausted:
        status,reason = "BUDGET_LIMITED","attempt budget exhausted before deletion minimality check"
    else:
        status,reason = "REDUCED","same violation preserved through final replay"
    return ReductionReport(status,original,current,len(original.operations),len(current.operations),
        attempts,accepted,rejected,attempts+2,perf_counter()-start,budget_exhausted,final_replay,reason)
