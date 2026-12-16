import ast
import inspect
import pytest
from pydantic import ValidationError
from hypothesis import given, strategies as st
from backend.app.contracts.models import *
from backend.app.contracts.validation import diagnose, require_authority
from backend.app.reference.model import ReferenceModel
from backend.app.demo.service import RefundService, create_app


def contract(pending="ACTIVE_POLICY", approved="PRESERVE_APPROVAL", old_cap=2000000, new_cap=2000000):
    old = PolicySnapshot(version="old", approval_limit_minor=1000000, aggregate_cap_minor=old_cap)
    new = PolicySnapshot(version="new", approval_limit_minor=500000, aggregate_cap_minor=new_cap)
    clauses = tuple(TransitionClause(subject=s, rule=r) for s, r in [
        ("pending", pending), ("approved", approved), ("completed", "SETTLED_AND_IDEMPOTENT"),
        ("rejected", "TERMINAL"), ("aggregate", "ACTIVE_CAP_NEW_PAYOUTS")])
    draft = TransitionContract(contract_id="sample", old_policy=old, new_policy=new,
        change=PolicyChange(from_version="old", to_version="new", activation_id="switch-1"),
        clauses=clauses, invariants=tuple(ProtectedInvariant(rule_id=i) for i in
        ("NO_DUPLICATE_PAYOUT", "REJECTED_TERMINAL", "SETTLED_PRESERVED", "ACTIVE_CAP")),
        approval=ContractApproval(status="DRAFT"), fixture_id="empty-v1")
    return draft.model_copy(update={"approval": ContractApproval(status="APPROVED", approver_id="reviewer", approved_hash=draft.authority_hash())})


def op(kind, n, refund="r1", account="a1", amount=None, role=None):
    return TypedOperation(kind=kind, operation_id=f"op-{n}", refund_id=refund,
        account_id=account, amount_minor=amount, actor_role=role)


def run(ops, c=None):
    c = c or contract()
    ref, app = ReferenceModel(c), RefundService(c)
    results = []
    for item in ops:
        expected, actual = ref.apply(item), app.execute(item)
        assert expected == actual
        results.append(actual)
    return results


@pytest.mark.parametrize("pending,accepted", [("ACTIVE_POLICY", False), ("CREATION_POLICY", True)])
def test_pending_transition(pending, accepted):
    results = run([op("CREATE", 1, amount=800000), op("ACTIVATE", 2), op("APPROVE", 3, role="approver")], contract(pending=pending))
    assert results[-1].accepted is accepted
    assert results[-1].reason == ("APPROVED" if accepted else "APPROVAL_LIMIT")
    assert results[-1].provenance.creation_policy == "old"


def test_approval_then_payment_and_recheck():
    seq = [op("CREATE", 1, amount=800000), op("APPROVE", 2, role="approver"), op("ACTIVATE", 3), op("DISBURSE", 4)]
    assert run(seq)[-1].reason == "PAID"
    assert run(seq, contract(approved="RECHECK_ON_PAYMENT"))[-1].reason == "PAYMENT_RECHECK"


def test_paid_retry_and_rejection_terminal():
    paid = run([op("CREATE", 1, amount=100000), op("APPROVE", 2, role="approver"), op("DISBURSE", 3), op("ACTIVATE", 4), op("RETRY", 5)])
    assert paid[-1].reason == "ALREADY_PAID" and len(paid[-1].ledger) == 1
    rejected = run([op("CREATE", 1, amount=100000), op("REJECT", 2, role="approver"), op("ACTIVATE", 3), op("APPROVE", 4, role="approver")])
    assert rejected[-1].reason == "INVALID_STATE"


def test_aggregate_history_and_boundaries():
    seq = [op("CREATE", 1, amount=900000), op("APPROVE", 2, role="approver"), op("DISBURSE", 3),
           op("ACTIVATE", 4), op("CREATE", 5, refund="r2", amount=1),
           op("APPROVE", 6, refund="r2", role="approver"), op("DISBURSE", 7, refund="r2")]
    results = run(seq, contract(old_cap=1000000, new_cap=500000))
    assert results[-1].reason == "AGGREGATE_CAP" and results[-1].ledger == (("r1", "a1", 900000),)
    seq2 = [op("CREATE", 1, amount=500000), op("APPROVE", 2, role="approver"), op("DISBURSE", 3),
            op("CREATE", 4, refund="r2", amount=1), op("APPROVE", 5, refund="r2", role="approver"), op("DISBURSE", 6, refund="r2")]
    assert run(seq2, contract(old_cap=500000))[-1].reason == "AGGREGATE_CAP"


def test_account_isolation_and_invalid_amounts():
    results = run([op("CREATE", 1, amount=500000), op("APPROVE", 2, role="approver"),
        op("DISBURSE", 3), op("CREATE", 4, refund="r2", account="a2", amount=500000),
        op("APPROVE", 5, refund="r2", account="a2", role="approver"),
        op("DISBURSE", 6, refund="r2", account="a2")], contract(old_cap=500000))
    assert results[-1].accepted and len(results[-1].ledger) == 2
    for amount in (0, -1):
        assert run([op("CREATE", 1, amount=amount)])[0].reason == "INVALID_AMOUNT"
    with pytest.raises(ValidationError):
        op("CREATE", 1, amount=1.5)


def test_authorization_ownership_and_reset():
    c = contract()
    run([op("CREATE", 1, amount=1), op("APPROVE", 2, role="viewer"), op("APPROVE", 3, account="other", role="approver")], c)
    app = create_app(c, test_mode=True)
    assert app.state.service.execute(op("CREATE", 1, amount=1)).accepted
    app.state.service.reset()
    observed = app.state.service.execute(op("OBSERVE", 2))
    assert observed.records == () and observed.ledger == ()
    assert "/test/reset" in app.openapi()["paths"]
    assert "/test/reset" not in create_app(c).openapi()["paths"]



def test_validation_hash_and_independence():
    c = contract()
    assert diagnose(c) == []
    assert c.content_hash() == TransitionContract.model_validate_json(c.model_dump_json()).content_hash()
    assert any(d.rule_id == "MISSING_CLAUSE" for d in diagnose(c.model_copy(update={"clauses": c.clauses[:-1]})))
    assert any(d.rule_id == "INVARIANT_CONFLICT" for d in diagnose(c.model_copy(update={"clauses": tuple(x.model_copy(update={"rule": "RECHECK_ON_PAYMENT"}) if x.subject == "approved" else x for x in c.clauses), "invariants": c.invariants + (ProtectedInvariant(rule_id="NO_PAYMENT_RECHECK"),)})))
    assert any(d.rule_id == "APPROVAL_IDENTITY" for d in diagnose(c.model_copy(update={"fixture_id": "changed"})))
    for module, forbidden in [("backend.app.reference.model", "backend.app.demo"), ("backend.app.demo.service", "backend.app.reference")]:
        tree = ast.parse(inspect.getsource(__import__(module, fromlist=["*"])))
        assert all(not node.module.startswith(forbidden) for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module)
    with pytest.raises(ValidationError):
        PolicySnapshot(version="x", approval_limit_minor=0, aggregate_cap_minor=1)
    with pytest.raises(ValidationError):
        PolicySnapshot(version="x", approval_limit_minor=1, aggregate_cap_minor=1, schema_version=2)
    with pytest.raises(ValidationError):
        op("DELETE", 1)


@given(st.integers(min_value=1, max_value=1000001))
def test_minor_unit_approval_boundary(amount):
    result = run([op("CREATE", 1, amount=amount), op("APPROVE", 2, role="approver")])[-1]
    assert result.accepted == (amount <= 1000000)
