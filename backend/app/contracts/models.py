"""Supported, deliberately small contract grammar. Money is integer minor units."""
from __future__ import annotations

from enum import StrEnum
from hashlib import sha256
import json
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    def canonical(self) -> str:
        return json.dumps(self.model_dump(mode="json", exclude_none=True), sort_keys=True, separators=(",", ":"))

    def content_hash(self) -> str:
        return sha256(self.canonical().encode()).hexdigest()


class Status(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PAID = "PAID"


class PendingRule(StrEnum):
    ACTIVE_POLICY = "ACTIVE_POLICY"
    CREATION_POLICY = "CREATION_POLICY"


class ApprovedRule(StrEnum):
    PRESERVE_APPROVAL = "PRESERVE_APPROVAL"
    RECHECK_ON_PAYMENT = "RECHECK_ON_PAYMENT"


class PolicySnapshot(StrictModel):
    schema_version: Literal[1] = 1
    version: str = Field(min_length=1)
    approval_limit_minor: int = Field(gt=0)
    aggregate_cap_minor: int = Field(gt=0)
    approver_roles: tuple[str, ...] = ("approver",)

    @model_validator(mode="after")
    def roles_present(self):
        if not self.approver_roles or any(not r for r in self.approver_roles):
            raise ValueError("approver_roles must contain nonempty roles")
        return self


class PolicyChange(StrictModel):
    from_version: str
    to_version: str
    activation_id: str


class TransitionClause(StrictModel):
    subject: Literal["pending", "approved", "completed", "rejected", "aggregate"]
    rule: str


class ProtectedInvariant(StrictModel):
    rule_id: Literal["NO_DUPLICATE_PAYOUT", "REJECTED_TERMINAL", "SETTLED_PRESERVED", "ACTIVE_CAP", "NO_PAYMENT_RECHECK"]


class ContractApproval(StrictModel):
    status: Literal["DRAFT", "APPROVED", "REJECTED"]
    approver_id: str | None = None
    approved_hash: str | None = None


class TransitionContract(StrictModel):
    schema_version: Literal[1] = 1
    contract_id: str = Field(min_length=1)
    old_policy: PolicySnapshot
    new_policy: PolicySnapshot
    change: PolicyChange
    clauses: tuple[TransitionClause, ...]
    invariants: tuple[ProtectedInvariant, ...]
    approval: ContractApproval
    fixture_id: str = Field(min_length=1)
    max_actions: int = Field(default=30, ge=1, le=100)
    max_records: int = Field(default=20, ge=1, le=100)

    def authority_hash(self) -> str:
        return sha256(json.dumps(self.model_dump(mode="json", exclude={"approval"}), sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def rule(self, subject: str) -> str:
        return next(c.rule for c in self.clauses if c.subject == subject)


class PolicyProvenance(StrictModel):
    creation_policy: str | None = None
    approval_policy: str | None = None
    payout_policy: str | None = None
    retry_policy: str | None = None
    activation_id: str | None = None
    operation_id: str
    account_id: str
    refund_id: str


class WorkflowState(StrictModel):
    refund_id: str
    account_id: str
    amount_minor: int = Field(gt=0)
    status: Status
    creation_policy: str
    approval_policy: str | None = None
    payout_policy: str | None = None


class TypedOperation(StrictModel):
    kind: Literal["CREATE", "APPROVE", "REJECT", "DISBURSE", "RETRY", "ACTIVATE", "OBSERVE"]
    operation_id: str = Field(min_length=1)
    account_id: str = Field(min_length=1)
    refund_id: str = Field(min_length=1)
    amount_minor: int | None = None
    actor_role: str | None = None


class Observation(StrictModel):
    operation_id: str
    accepted: bool
    reason: str
    active_policy: str
    records: tuple[WorkflowState, ...]
    ledger: tuple[tuple[str, str, int], ...]  # refund, recipient account, amount
    provenance: PolicyProvenance | None = None


class ExecutionTrace(StrictModel):
    fixture_id: str
    observations: tuple[Observation, ...]


class EvidenceObligation(StrictModel):
    rule_id: str
    operation_id: str
    expected: Observation
    actual: Observation | None = None
