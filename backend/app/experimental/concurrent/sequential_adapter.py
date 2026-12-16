"""Original CTDWS plans on the independent-connection synthetic target."""
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
from time import perf_counter
from backend.app.demo.service import RefundService
from backend.app.reference.model import ReferenceModel
from backend.app.planner.synthesis import Plan,synthesize
from backend.app.verification.engine import compare
from .target import IndependentConnectionTarget
from .harness import _split_capacity_payment
from .execute import _split_retry


@dataclass(frozen=True)
class SequentialExecution:
    plan_id: str
    candidate_identity: str
    status: str
    operations: int
    setup_operations: int
    probe_operations: int
    discrepancies: tuple[str,...]
    seconds: float


def _eligible(path,contract,op):
    db=sqlite3.connect(path,timeout=2)
    try:
        row=db.execute('SELECT account,amount,status FROM refunds WHERE id=?',(op.refund_id,)).fetchone()
        active=db.execute("SELECT value FROM meta WHERE key='active'").fetchone()[0]
        policy=contract.old_policy if active==contract.old_policy.version else contract.new_policy
        if not row or row[0]!=op.account_id or row[2]!='APPROVED':return False,policy,active
        if contract.rule('approved')=='RECHECK_ON_PAYMENT' and row[1]>policy.approval_limit_minor:
            return False,policy,active
        spent=db.execute('SELECT COALESCE(SUM(amount),0) FROM payouts WHERE account=?',(row[0],)).fetchone()[0]
        if spent+row[1]>policy.aggregate_cap_minor:return False,policy,active
        return True,policy,active
    finally:db.close()


def _apply(target,path,contract,op,fault):
    if fault in (None,'stale_pending') or op.kind not in ('DISBURSE','RETRY'):
        return target.execute(op)
    eligible,policy,active=_eligible(path,contract,op)
    if not eligible:return target.execute(op)
    activation_id=contract.change.activation_id if active==contract.new_policy.version else None
    event=lambda:0
    if fault=='split_cap':
        return _split_capacity_payment(path,op,None,event,[],RLock(),activation_id,
                                       policy.aggregate_cap_minor,False)
    if fault=='split_retry':
        return _split_retry(path,op,None,event,[],RLock(),activation_id,target,False)
    raise ValueError('unsupported concurrent fault')


def execute_plan(contract,plan:Plan,*,fault=None):
    if fault not in (None,'stale_pending','split_cap','split_retry'):
        raise ValueError('unsupported synthetic fault')
    start=perf_counter()
    with TemporaryDirectory(prefix='logicguard-sequential-adapter-') as directory:
        path=str(Path(directory)/'refund.sqlite3')
        initializer=RefundService(contract,path)
        target=IndependentConnectionTarget(contract,path,
                                           fault='stale_pending' if fault=='stale_pending' else None)
        oracle=ReferenceModel(contract)
        differences=[]
        try:
            for i,op in enumerate(plan.operations):
                expected=oracle.apply(op)
                actual=_apply(target,path,contract,op,fault)
                discrepancy=compare(expected,actual,plan,i,contract)
                if discrepancy:differences.append(discrepancy.fingerprint)
        except (ValueError,sqlite3.Error) as exc:
            return SequentialExecution(plan.trace_id,f'independent-sqlite-{fault or "correct"}',
                'INCOMPATIBLE',i,len(plan.operations[:plan.activation_index]),
                len(plan.operations[plan.activation_index:]),tuple(differences),perf_counter()-start)
        finally:initializer.db.close()
    return SequentialExecution(plan.trace_id,f'independent-sqlite-{fault or "correct"}',
        'COMPLETE',len(plan.operations),plan.activation_index,
        len(plan.operations)-plan.activation_index,tuple(differences),perf_counter()-start)


def execute_ctdws(contract,*,fault=None,trace_budget=100,operation_budget=1000):
    if trace_budget<0 or operation_budget<0:raise ValueError('negative budget')
    out=[];remaining=operation_budget
    for plan in synthesize(contract)[:trace_budget]:
        if len(plan.operations)>remaining:continue
        remaining-=len(plan.operations)
        out.append(execute_plan(contract,plan,fault=fault))
    return tuple(out)
