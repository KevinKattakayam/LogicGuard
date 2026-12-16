"""Fresh-fixture deterministic confirmation with bounded repeated executions."""
from dataclasses import dataclass
from typing import Callable
from backend.app.contracts.models import TransitionContract
from backend.app.planner.synthesis import Plan
from backend.app.verification.engine import RunResult, execute


@dataclass(frozen=True)
class ReplayReport:
    status: str
    original: RunResult
    attempts: tuple[RunResult, ...]
    target_fingerprint: str | None
    required_confirmations: int
    candidate_id: str
    reason: str


def confirm(contract: TransitionContract, plan: Plan, candidate_id: str,
            original: RunResult | None = None, confirmations: int = 2,
            execution_budget: int = 3,
            should_stop: Callable[[], bool] | None = None) -> ReplayReport:
    if confirmations < 2 or execution_budget < 0:
        raise ValueError("at least two confirmations and nonnegative budget required")
    def execute_once():
        fault = candidate_id if candidate_id != "correct" else None
        return (execute(contract, plan, fault, should_stop=should_stop)
                if should_stop is not None else execute(contract, plan, fault))

    initial = original or execute_once()
    target = initial.discrepancies[0].fingerprint if initial.discrepancies else None
    if initial.status == "INCOMPATIBLE_EXECUTION":
        return ReplayReport("INCOMPATIBLE", initial, (), target, confirmations, candidate_id, initial.reason)
    if initial.status == "INFRASTRUCTURE_FAILURE":
        return ReplayReport("INFRASTRUCTURE_ERROR", initial, (), target, confirmations, candidate_id, initial.reason)
    if initial.status != "COMPLETE" or not target:
        return ReplayReport("NOT_REPRODUCED", initial, (), target, confirmations, candidate_id, "original has no complete discrepancy")
    if execution_budget < confirmations:
        return ReplayReport("BUDGET_EXHAUSTED", initial, (), target, confirmations, candidate_id, "confirmation budget insufficient")
    attempts = []
    for _ in range(confirmations):
        result = execute_once()
        attempts.append(result)
        if result.status == "INCOMPATIBLE_EXECUTION":
            return ReplayReport("INCOMPATIBLE", initial, tuple(attempts), target, confirmations, candidate_id, result.reason)
        if result.status == "INFRASTRUCTURE_FAILURE":
            return ReplayReport("INFRASTRUCTURE_ERROR", initial, tuple(attempts), target, confirmations, candidate_id, result.reason)
    matching = [any(d.fingerprint == target for d in r.discrepancies) for r in attempts]
    if all(matching):
        status, reason = "CONFIRMED", "same semantic violation in every fresh execution"
    elif any(matching):
        status, reason = "UNSTABLE", "semantic violation varied across fresh executions"
    else:
        status, reason = "NOT_REPRODUCED", "semantic violation absent in fresh executions"
    return ReplayReport(status, initial, tuple(attempts), target, confirmations, candidate_id, reason)
