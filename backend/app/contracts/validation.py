from pydantic import BaseModel
from .models import TransitionContract


class Diagnostic(BaseModel):
    path: str
    rule_id: str
    explanation: str


SUPPORTED = {
    "pending": {"ACTIVE_POLICY", "CREATION_POLICY"},
    "approved": {"PRESERVE_APPROVAL", "RECHECK_ON_PAYMENT"},
    "completed": {"SETTLED_AND_IDEMPOTENT"},
    "rejected": {"TERMINAL"},
    "aggregate": {"ACTIVE_CAP_NEW_PAYOUTS"},
}
REQUIRED = set(SUPPORTED)


def diagnose(c: TransitionContract) -> list[Diagnostic]:
    out = []
    def add(path, rule, message):
        out.append(Diagnostic(path=path, rule_id=rule, explanation=message))
    if c.old_policy.version == c.new_policy.version or c.change.from_version != c.old_policy.version or c.change.to_version != c.new_policy.version:
        add("change", "VERSION_CHAIN", "change must connect distinct policy versions")
    seen = set()
    for i, clause in enumerate(c.clauses):
        if clause.subject in seen:
            add(f"clauses.{i}", "DUPLICATE_CLAUSE", "one rule per subject is required")
        seen.add(clause.subject)
        if clause.rule not in SUPPORTED[clause.subject]:
            add(f"clauses.{i}.rule", "UNSUPPORTED_RULE", "rule is outside the supported contract grammar")
    for subject in sorted(REQUIRED - seen):
        add("clauses", "MISSING_CLAUSE", f"missing {subject} semantics")
    rules = {x.subject: x.rule for x in c.clauses}
    inv = {x.rule_id for x in c.invariants}
    required_inv = {"NO_DUPLICATE_PAYOUT", "REJECTED_TERMINAL", "SETTLED_PRESERVED", "ACTIVE_CAP"}
    for item in sorted(required_inv - inv):
        add("invariants", "MISSING_INVARIANT", f"missing {item}")
    if rules.get("approved") == "RECHECK_ON_PAYMENT" and "NO_PAYMENT_RECHECK" in inv:
        add("invariants", "INVARIANT_CONFLICT", "NO_PAYMENT_RECHECK conflicts with RECHECK_ON_PAYMENT")
    if c.approval.status != "APPROVED":
        add("approval.status", "NOT_APPROVED", "contract is not approved release authority")
    if not c.approval.approver_id or c.approval.approved_hash != c.authority_hash():
        add("approval", "APPROVAL_IDENTITY", "approver and matching contract hash are required")
    return out


def require_authority(c: TransitionContract) -> None:
    errors = diagnose(c)
    if errors:
        raise ValueError([e.model_dump() for e in errors])
