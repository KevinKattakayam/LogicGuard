"""Version-bound engineering finding, with complete audit observations."""
from dataclasses import dataclass, asdict
from hashlib import sha256
import json
from backend.app.contracts.models import TransitionContract, TypedOperation, Observation
from backend.app.planner.synthesis import Plan
from backend.app.verification.engine import Discrepancy
from .replay import ReplayReport
from .minimize import ReductionReport
from .diagnosis import Diagnosis


@dataclass(frozen=True)
class Finding:
    schema_version: int
    contract_id: str
    contract_hash: str
    old_policy_version: str
    old_policy_hash: str
    new_policy_version: str
    new_policy_hash: str
    fixture_id: str
    reference_id: str
    candidate_id: str
    adapter_id: str
    obligation_id: str
    rule_ids: tuple[str, ...]
    operations: tuple[TypedOperation, ...]
    activation_index: int
    expected: tuple[Observation, ...]
    actual: tuple[Observation, ...]
    discrepancy: Discrepancy
    reproduction_status: str
    diagnosis_status: str
    reduced_operations: tuple[TypedOperation, ...] | None
    limitations: tuple[str, ...]

    def canonical(self) -> str:
        from backend.app.assurance.bundle import _plain
        return json.dumps(_plain(self),sort_keys=True,separators=(",", ":"),ensure_ascii=False)

    def content_hash(self) -> str:
        return sha256(self.canonical().encode()).hexdigest()


def build_finding(contract: TransitionContract, plan: Plan, candidate_id: str,
                  replay: ReplayReport, reduction: ReductionReport | None = None,
                  diagnosis: Diagnosis | None = None) -> Finding:
    if replay.original.status!="COMPLETE" or not replay.original.discrepancies:
        raise ValueError("complete original discrepancy required")
    d=replay.original.discrepancies[0]
    return Finding(1,contract.contract_id,contract.authority_hash(),
        contract.old_policy.version,contract.old_policy.content_hash(),
        contract.new_policy.version,contract.new_policy.content_hash(),contract.fixture_id,
        "reference-model-v1",candidate_id,"sqlite-local",plan.obligation_id,d.rule_ids,
        plan.operations,plan.activation_index,replay.original.expected,replay.original.actual,d,
        replay.status,diagnosis.status if diagnosis else "NOT_RUN",
        reduction.reduced.operations if reduction and reduction.status in ("REDUCED","BUDGET_LIMITED") else None,
        ("synthetic local candidate", "hash is not a signature", "oracle requires independent human review"))
