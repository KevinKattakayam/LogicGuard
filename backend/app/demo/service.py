"""SQLite candidate implementation. Decision logic intentionally separate from oracle."""
import sqlite3
from threading import RLock
from fastapi import FastAPI, HTTPException
from backend.app.contracts.models import (TransitionContract, TypedOperation, Observation,
    WorkflowState, PolicyProvenance, Status)
from backend.app.contracts.validation import require_authority


class RefundService:
    def __init__(self, contract: TransitionContract, path: str = ":memory:", fault: str | None = None):
        require_authority(contract)
        self.contract = contract
        supported_faults = {None, "stale_pending", "revoke_approval", "retry_reset", "reopen_rejected", "stale_cap",
                            "approval_bypasses_cap", "cross_account_cap", "recheck_creation_policy"}
        if fault not in supported_faults:
            raise ValueError("unsupported test fault")
        self.fault = fault
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.lock = RLock()
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS refunds(id TEXT PRIMARY KEY, account TEXT NOT NULL,
          amount INTEGER NOT NULL CHECK(amount>0), status TEXT NOT NULL,
          creation_policy TEXT NOT NULL, approval_policy TEXT, payout_policy TEXT);
        CREATE TABLE IF NOT EXISTS payouts(refund_id TEXT PRIMARY KEY, account TEXT NOT NULL, amount INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS used_ops(id TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        self.reset()

    def reset(self):
        with self.lock, self.db:
            self.db.execute("DELETE FROM payouts")
            self.db.execute("DELETE FROM refunds")
            self.db.execute("DELETE FROM used_ops")
            self.db.execute("DELETE FROM meta")
            self.db.execute("INSERT INTO meta VALUES('active',?)", (self.contract.old_policy.version,))
            self.db.execute("INSERT INTO meta VALUES('count','0')")

    def _meta(self, key):
        return self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()[0]

    def _policy(self, version):
        return self.contract.old_policy if version == self.contract.old_policy.version else self.contract.new_policy

    def execute(self, op: TypedOperation) -> Observation:
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                result = self._execute_locked(op)
                self.db.execute("COMMIT")
                return result
            except Exception:
                self.db.execute("ROLLBACK")
                raise

    def _execute_locked(self, op):
        count = int(self._meta("count")) + 1
        if count > self.contract.max_actions:
            raise ValueError("action bound exceeded")
        if self.db.execute("SELECT 1 FROM used_ops WHERE id=?", (op.operation_id,)).fetchone():
            raise ValueError("operation identity reused")
        self.db.execute("INSERT INTO used_ops VALUES(?)", (op.operation_id,))
        self.db.execute("UPDATE meta SET value=? WHERE key='count'", (str(count),))
        active = self._meta("active")
        current = self._policy(active)
        row = self.db.execute("SELECT id,account,amount,status,creation_policy,approval_policy,payout_policy FROM refunds WHERE id=?", (op.refund_id,)).fetchone()
        ok, reason = False, "INVALID_STATE"
        if op.kind == "ACTIVATE":
            if active == self.contract.old_policy.version:
                self.db.execute("UPDATE meta SET value=? WHERE key='active'", (self.contract.new_policy.version,))
                ok, reason = True, "ACTIVATED"
            else:
                reason = "ALREADY_ACTIVE"
        elif op.kind == "CREATE":
            if op.amount_minor is None or op.amount_minor <= 0:
                reason = "INVALID_AMOUNT"
            elif row:
                reason = "ALREADY_EXISTS"
            elif self.db.execute("SELECT COUNT(*) FROM refunds").fetchone()[0] >= self.contract.max_records:
                reason = "RECORD_BOUND"
            else:
                self.db.execute("INSERT INTO refunds VALUES(?,?,?,?,?,?,?)", (op.refund_id, op.account_id, op.amount_minor, "PENDING", active, None, None))
                ok, reason = True, "CREATED"
        elif op.kind == "OBSERVE":
            ok, reason = True, "OBSERVED"
        elif row is None:
            reason = "NOT_FOUND"
        elif row[1] != op.account_id:
            reason = "ACCOUNT_MISMATCH"
        elif op.kind == "APPROVE":
            basis = current if self.contract.rule("pending") == "ACTIVE_POLICY" and self.fault != "stale_pending" else self._policy(row[4])
            if row[3] != "PENDING" and not (self.fault == "reopen_rejected" and active == self.contract.new_policy.version and row[3] == "REJECTED"):
                reason = "INVALID_STATE"
            elif op.actor_role not in basis.approver_roles:
                reason = "UNAUTHORIZED"
            elif row[2] > basis.approval_limit_minor:
                reason = "APPROVAL_LIMIT"
            else:
                self.db.execute("UPDATE refunds SET status='APPROVED',approval_policy=? WHERE id=?", (basis.version, op.refund_id))
                ok, reason = True, "APPROVED"
        elif op.kind == "REJECT":
            if op.actor_role not in current.approver_roles:
                reason = "UNAUTHORIZED"
            elif row[3] == "PENDING":
                self.db.execute("UPDATE refunds SET status='REJECTED' WHERE id=?", (op.refund_id,))
                ok, reason = True, "REJECTED"
        elif op.kind in ("DISBURSE", "RETRY"):
            if row[3] == "PAID" and not (self.fault == "retry_reset" and op.kind == "RETRY" and active == self.contract.new_policy.version):
                reason = "ALREADY_PAID"
            elif row[3] == "PAID" and self.fault == "retry_reset" and op.kind == "RETRY":
                self.db.execute("UPDATE payouts SET amount=amount+? WHERE refund_id=?", (row[2], op.refund_id))
                ok, reason = True, "PAID"
            elif row[3] != "APPROVED":
                reason = "INVALID_STATE"
            elif self.fault == "revoke_approval" and active == self.contract.new_policy.version and row[5] == self.contract.old_policy.version and row[2] > current.approval_limit_minor:
                reason = "PAYMENT_RECHECK"
            elif self.contract.rule("approved") == "RECHECK_ON_PAYMENT" and row[2] > (
                self._policy(row[4]).approval_limit_minor if self.fault == "recheck_creation_policy" and
                active == self.contract.new_policy.version else current.approval_limit_minor):
                reason = "PAYMENT_RECHECK"
            else:
                spent = self.db.execute("SELECT COALESCE(SUM(amount),0) FROM payouts" if
                    self.fault == "cross_account_cap" and active == self.contract.new_policy.version else
                    "SELECT COALESCE(SUM(amount),0) FROM payouts WHERE account=?",
                    () if self.fault == "cross_account_cap" and active == self.contract.new_policy.version else (row[1],)).fetchone()[0]
                cap = self.contract.old_policy.aggregate_cap_minor if self.fault == "stale_cap" and active == self.contract.new_policy.version else current.aggregate_cap_minor
                bypass = (self.fault == "approval_bypasses_cap" and active == self.contract.new_policy.version and
                          self.contract.rule("approved") == "PRESERVE_APPROVAL" and row[5] == self.contract.old_policy.version)
                if spent + row[2] > cap and not bypass:
                    reason = "AGGREGATE_CAP"
                else:
                    self.db.execute("INSERT INTO payouts VALUES(?,?,?)", (op.refund_id, row[1], row[2]))
                    self.db.execute("UPDATE refunds SET status='PAID',payout_policy=? WHERE id=?", (active, op.refund_id))
                    ok, reason = True, "PAID"
        else:
            raise ValueError("unsupported operation")
        records = tuple(WorkflowState(refund_id=r[0], account_id=r[1], amount_minor=r[2], status=Status(r[3]),
            creation_policy=r[4], approval_policy=r[5], payout_policy=r[6]) for r in self.db.execute(
            "SELECT id,account,amount,status,creation_policy,approval_policy,payout_policy FROM refunds ORDER BY id"))
        ledger = tuple(tuple(r) for r in self.db.execute("SELECT refund_id,account,amount FROM payouts ORDER BY refund_id"))
        rec = next((r for r in records if r.refund_id == op.refund_id), None)
        activation = self.contract.change.activation_id if self._meta("active") == self.contract.new_policy.version else None
        provenance = None
        if rec and op.kind not in ("ACTIVATE", "OBSERVE"):
            provenance = PolicyProvenance(creation_policy=rec.creation_policy, approval_policy=rec.approval_policy,
                payout_policy=rec.payout_policy, retry_policy=active if op.kind == "RETRY" else None,
                activation_id=activation, operation_id=op.operation_id, account_id=op.account_id, refund_id=op.refund_id)
        return Observation(operation_id=op.operation_id, accepted=ok, reason=reason,
            active_policy=self._meta("active"), records=records, ledger=ledger, provenance=provenance)


def create_app(contract: TransitionContract, path: str = ":memory:", test_mode: bool = False, fault: str | None = None) -> FastAPI:
    if fault and not test_mode:
        raise ValueError("faults require explicit test mode")
    service = RefundService(contract, path, fault)
    app = FastAPI(title="LogicGuard synthetic refund service")
    app.state.service = service

    @app.post("/operations", response_model=Observation)
    async def operate(op: TypedOperation):
        if op.kind == "ACTIVATE" and not test_mode:
            raise HTTPException(403, "activation is available only in test mode")
        try:
            return service.execute(op)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    if test_mode:
        @app.post("/test/reset")
        async def reset():
            service.reset()
            return {"fixture_id": contract.fixture_id}
    return app
