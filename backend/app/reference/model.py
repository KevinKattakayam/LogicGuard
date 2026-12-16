"""Independent in-memory oracle. No imports from demo service."""
from backend.app.contracts.models import (TransitionContract, TypedOperation, WorkflowState, Status,
    Observation, PolicyProvenance)
from backend.app.contracts.validation import require_authority, diagnose


class ReferenceModel:
    def __init__(self, contract: TransitionContract, *, simulation: bool = False):
        if simulation:
            errors = [e for e in diagnose(contract) if e.rule_id not in ("NOT_APPROVED", "APPROVAL_IDENTITY")]
            if errors:
                raise ValueError([e.model_dump() for e in errors])
        else:
            require_authority(contract)
        self.contract = contract
        self.active = contract.old_policy
        self.records: dict[str, WorkflowState] = {}
        self.ledger: dict[str, tuple[str, str, int]] = {}
        self.operations: set[str] = set()
        self.activation_id: str | None = None
        self.count = 0

    def apply(self, op: TypedOperation) -> Observation:
        self.count += 1
        if self.count > self.contract.max_actions:
            raise ValueError("action bound exceeded")
        if op.operation_id in self.operations:
            raise ValueError("operation identity reused")
        self.operations.add(op.operation_id)
        accepted, reason = False, "INVALID_STATE"
        provenance = None
        rec = self.records.get(op.refund_id)
        policy = self.active
        governing = None
        if op.kind == "ACTIVATE":
            if self.active.version == self.contract.old_policy.version:
                self.active = self.contract.new_policy
                self.activation_id = self.contract.change.activation_id
                accepted, reason = True, "ACTIVATED"
            else:
                reason = "ALREADY_ACTIVE"
        elif op.kind == "CREATE":
            if op.amount_minor is None or op.amount_minor <= 0:
                reason = "INVALID_AMOUNT"
            elif rec:
                reason = "ALREADY_EXISTS"
            elif len(self.records) >= self.contract.max_records:
                reason = "RECORD_BOUND"
            else:
                rec = WorkflowState(refund_id=op.refund_id, account_id=op.account_id,
                    amount_minor=op.amount_minor, status=Status.PENDING, creation_policy=policy.version)
                self.records[op.refund_id] = rec
                accepted, reason = True, "CREATED"
        elif op.kind == "OBSERVE":
            accepted, reason = True, "OBSERVED"
        elif rec is None:
            reason = "NOT_FOUND"
        elif rec.account_id != op.account_id:
            reason = "ACCOUNT_MISMATCH"
        elif op.kind == "APPROVE":
            governing = self.active if self.contract.rule("pending") == "ACTIVE_POLICY" else self._policy(rec.creation_policy)
            if rec.status != Status.PENDING:
                reason = "INVALID_STATE"
            elif op.actor_role not in governing.approver_roles:
                reason = "UNAUTHORIZED"
            elif rec.amount_minor > governing.approval_limit_minor:
                reason = "APPROVAL_LIMIT"
            else:
                rec = rec.model_copy(update={"status": Status.APPROVED, "approval_policy": governing.version})
                self.records[op.refund_id] = rec
                accepted, reason = True, "APPROVED"
        elif op.kind == "REJECT":
            if rec.status == Status.PENDING and op.actor_role in policy.approver_roles:
                rec = rec.model_copy(update={"status": Status.REJECTED})
                self.records[op.refund_id] = rec
                accepted, reason = True, "REJECTED"
            elif op.actor_role not in policy.approver_roles:
                reason = "UNAUTHORIZED"
        elif op.kind in ("DISBURSE", "RETRY"):
            governing = policy
            if rec.status == Status.PAID:
                reason = "ALREADY_PAID"
            elif rec.status != Status.APPROVED:
                reason = "INVALID_STATE"
            elif self.contract.rule("approved") == "RECHECK_ON_PAYMENT" and rec.amount_minor > policy.approval_limit_minor:
                reason = "PAYMENT_RECHECK"
            elif sum(x[2] for x in self.ledger.values() if x[1] == rec.account_id) + rec.amount_minor > policy.aggregate_cap_minor:
                reason = "AGGREGATE_CAP"
            else:
                self.ledger[rec.refund_id] = (rec.refund_id, rec.account_id, rec.amount_minor)
                rec = rec.model_copy(update={"status": Status.PAID, "payout_policy": policy.version})
                self.records[op.refund_id] = rec
                accepted, reason = True, "PAID"
        else:
            raise ValueError("unsupported operation")
        if rec is not None and op.kind not in ("ACTIVATE", "OBSERVE"):
            provenance = PolicyProvenance(creation_policy=rec.creation_policy,
                approval_policy=rec.approval_policy, payout_policy=rec.payout_policy,
                retry_policy=policy.version if op.kind == "RETRY" else None,
                activation_id=self.activation_id, operation_id=op.operation_id,
                account_id=op.account_id, refund_id=op.refund_id)
        return Observation(operation_id=op.operation_id, accepted=accepted, reason=reason,
            active_policy=self.active.version, records=tuple(self.records[k] for k in sorted(self.records)),
            ledger=tuple(self.ledger[k] for k in sorted(self.ledger)), provenance=provenance)

    def _policy(self, version: str):
        return self.contract.old_policy if version == self.contract.old_policy.version else self.contract.new_policy
