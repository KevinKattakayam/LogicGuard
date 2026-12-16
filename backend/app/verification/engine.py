"""Independent execution adapters and semantic differential evidence."""
from dataclasses import dataclass
from hashlib import sha256
import json
import sqlite3
from time import perf_counter
from typing import Protocol
from typing import Callable
from backend.app.contracts.models import TransitionContract, TypedOperation, Observation
from backend.app.reference.model import ReferenceModel
from backend.app.demo.service import RefundService
from backend.app.planner.synthesis import Plan
from backend.app.planner.analysis import compile_obligations


class ExecutionAdapter(Protocol):
    def reset(self) -> None: ...
    def apply(self, operation: TypedOperation) -> Observation: ...


class ReferenceAdapter:
    def __init__(self, contract: TransitionContract):
        self.contract = contract
        self.reset()

    def reset(self) -> None:
        self.model = ReferenceModel(self.contract)

    def apply(self, operation: TypedOperation) -> Observation:
        return self.model.apply(operation)


class SQLiteAdapter:
    def __init__(self, contract: TransitionContract, fault: str | None = None):
        self.service = RefundService(contract, fault=fault)

    def reset(self) -> None:
        self.service.reset()

    def apply(self, operation: TypedOperation) -> Observation:
        return self.service.execute(operation)


@dataclass(frozen=True)
class Discrepancy:
    obligation_id: str
    rule_ids: tuple[str, ...]
    trace_id: str
    operation_index: int
    operation_type: str
    expected: Observation
    actual: Observation
    affected_fields: tuple[str, ...]
    ledger_difference: bool
    policy_versions: tuple[str, str]
    classification: str
    fixture_id: str
    fingerprint: str


@dataclass(frozen=True)
class Witness:
    contract_hash: str
    old_policy_hash: str
    new_policy_hash: str
    fixture_id: str
    plan: Plan
    discrepancy: Discrepancy
    adapter_id: str
    candidate_version: str
    replay_confirmed: bool = False


@dataclass(frozen=True)
class RunResult:
    status: str
    expected: tuple[Observation, ...]
    actual: tuple[Observation, ...]
    discrepancies: tuple[Discrepancy, ...]
    operations_executed: int
    seconds: float
    reason: str = ""


@dataclass(frozen=True)
class EvidenceIssue:
    status: str
    trace_id: str
    operation_index: int
    reason: str


class RunAborted(RuntimeError):
    """A bounded synthetic run was cancelled or exceeded its deadline."""


def compare_evidence(expected: Observation | None, actual: Observation | None, plan: Plan,
                     index: int, contract: TransitionContract) -> Discrepancy | EvidenceIssue | None:
    if plan.obligation_id not in {o.id for o in compile_obligations(contract)}:
        return EvidenceIssue("INCOMPATIBLE_EXECUTION", plan.trace_id, index, "plan contract identity differs")
    if expected is None or actual is None:
        return EvidenceIssue("MISSING_OBSERVATION", plan.trace_id, index, "expected or actual observation absent")
    return compare(expected, actual, plan, index, contract)


def compare(expected: Observation | None, actual: Observation | None, plan: Plan,
            index: int, contract: TransitionContract) -> Discrepancy | None:
    if expected is None or actual is None:
        return None
    fields = tuple(k for k in ("accepted", "reason", "active_policy", "records", "ledger", "provenance")
                   if getattr(expected, k) != getattr(actual, k))
    if not fields:
        return None
    rules = next(o.rule_ids for o in compile_obligations(contract) if o.id == plan.obligation_id)
    fingerprint = semantic_fingerprint(plan, index, expected, actual, rules)
    return Discrepancy(plan.obligation_id, rules, plan.trace_id,
        index, plan.operations[index].kind, expected, actual, fields, "ledger" in fields,
        (expected.active_policy, actual.active_policy), "SEMANTIC_DISCREPANCY", contract.fixture_id, fingerprint)


def semantic_fingerprint(plan: Plan, index: int, expected: Observation, actual: Observation,
                         rules: tuple[str, ...]) -> str:
    """Stable across trace position and unrelated-record deletion, not root-cause identity."""
    op = plan.operations[index]
    def target(obs):
        record = next((r for r in obs.records if r.refund_id == op.refund_id), None)
        payout = next((x for x in obs.ledger if x[0] == op.refund_id), None)
        account_total = sum(x[2] for x in obs.ledger if x[1] == op.account_id)
        prov = obs.provenance
        return {
            "decision": (obs.accepted, obs.reason),
            "record": None if record is None else (record.status, record.amount_minor, record.account_id,
                record.creation_policy, record.approval_policy, record.payout_policy),
            "payout": payout,
            "account_total": account_total if expected.ledger != actual.ledger else None,
            "provenance": None if prov is None else (prov.creation_policy, prov.approval_policy,
                prov.payout_policy, prov.retry_policy, prov.activation_id),
        }
    payload = {"schema_version": 1, "obligation": plan.obligation_id, "rules": rules,
        "operation": op.kind, "refund": op.refund_id, "account": op.account_id,
        "amount": op.amount_minor, "expected": target(expected), "actual": target(actual)}
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def execute(contract: TransitionContract, plan: Plan, fault: str | None = None,
            should_stop: Callable[[], bool] | None = None) -> RunResult:
    start = perf_counter()
    if plan.obligation_id not in {o.id for o in compile_obligations(contract)}:
        return RunResult("INCOMPATIBLE_EXECUTION", (), (), (), 0, perf_counter()-start, "plan contract identity differs")
    ref: ExecutionAdapter = ReferenceAdapter(contract)
    candidate: ExecutionAdapter = SQLiteAdapter(contract, fault)
    expected, actual, differences = [], [], []
    for index, op in enumerate(plan.operations):
        if should_stop and should_stop():
            raise RunAborted("synthetic run cancelled or deadline exceeded")
        try:
            e = ref.apply(op)
            a = candidate.apply(op)
        except (ValueError, RuntimeError) as exc:
            return RunResult("INVALID_SCENARIO", tuple(expected), tuple(actual), tuple(differences), index,
                             perf_counter()-start, str(exc))
        except sqlite3.Error as exc:
            return RunResult("INFRASTRUCTURE_FAILURE", tuple(expected), tuple(actual), tuple(differences), index,
                             perf_counter()-start, str(exc))
        expected.append(e)
        actual.append(a)
        discrepancy = compare(e, a, plan, index, contract)
        if discrepancy:
            differences.append(discrepancy)
    return RunResult("COMPLETE", tuple(expected), tuple(actual), tuple(differences), len(plan.operations), perf_counter()-start)


def preserve_witness(contract: TransitionContract, plan: Plan, fault: str | None, version="demo-v1") -> Witness | None:
    result = execute(contract, plan, fault)
    if result.status != "COMPLETE" or not result.discrepancies:
        return None
    witness = Witness(contract.authority_hash(), contract.old_policy.content_hash(),
        contract.new_policy.content_hash(), contract.fixture_id, plan, result.discrepancies[0],
        "sqlite-local", version)
    from backend.app.assurance.replay import confirm
    replay = confirm(contract, plan, fault or "correct", result, confirmations=2, execution_budget=2)
    return Witness(**{**witness.__dict__, "replay_confirmed": replay.status == "CONFIRMED"})
