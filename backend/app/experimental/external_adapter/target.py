"""Independent in-memory refund REST target; no reference/demo-service imports."""
from dataclasses import dataclass
from threading import RLock
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from backend.app.contracts.models import TransitionContract
from backend.app.contracts.validation import require_authority

TARGET_VERSION = 'independent-memory-rest-v1'
FAULTS = {None, 'stale_pending', 'duplicate_retry', 'aggregate_bypass', 'reopen_rejected',
          'stale_exact_guard', 'reject_all_new_approvals', 'cap_exact_guard',
          'reject_all_new_payments', 'retry_exact_guard', 'retry_always_denied'}

class Command(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    id: str = Field(min_length=1, max_length=100)
    refund: str = Field(min_length=1, max_length=100)
    account: str = Field(min_length=1, max_length=100)
    minor: int | None = None
    role: str | None = None

class ResetRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    fixture_id: str

@dataclass
class Refund:
    owner: str
    minor: int
    state: str
    created_under: str
    approved_under: str | None = None
    paid_under: str | None = None

class IndependentRefundTarget:
    def __init__(self, contract: TransitionContract, fault: str | None = None):
        require_authority(contract)
        if fault not in FAULTS:raise ValueError('unsupported synthetic fault')
        self.contract, self.fault, self.lock = contract, fault, RLock()
        self.reset()

    def reset(self):
        with self.lock:
            self.active = self.contract.old_policy.version
            self.refunds: dict[str, Refund] = {}
            self.settlements: list[tuple[str, str, int]] = []
            self.used: set[str] = set()
            self.count = 0

    def _policy(self, version):
        if version == self.contract.old_policy.version:return self.contract.old_policy
        if version == self.contract.new_policy.version:return self.contract.new_policy
        raise ValueError('unknown policy version')

    def snapshot(self):
        with self.lock:
            return {'policy':self.active,
                'refunds':[{'id':key,'owner':r.owner,'minor':r.minor,'state':r.state,
                    'created_under':r.created_under,'approved_under':r.approved_under,
                    'paid_under':r.paid_under} for key,r in sorted(self.refunds.items())],
                'settlements':[{'refund':r,'owner':a,'minor':n}
                    for r,a,n in sorted(self.settlements)]}

    def execute(self, kind: str, cmd: Command):
        if kind not in {'CREATE','APPROVE','REJECT','DISBURSE','RETRY','ACTIVATE','OBSERVE'}:
            raise ValueError('unsupported operation')
        with self.lock:
            if cmd.id in self.used:raise ValueError('duplicate operation identity')
            if self.count >= self.contract.max_actions:raise ValueError('action bound exceeded')
            self.used.add(cmd.id);self.count += 1
            current = self._policy(self.active)
            refund = self.refunds.get(cmd.refund)
            accepted,reason = False,'INVALID_STATE'
            if kind == 'ACTIVATE':
                if self.active == self.contract.old_policy.version:
                    self.active = self.contract.new_policy.version
                    accepted,reason = True,'ACTIVATED'
                else:reason = 'ALREADY_ACTIVE'
            elif kind == 'CREATE':
                if cmd.minor is None or cmd.minor <= 0:reason = 'INVALID_AMOUNT'
                elif refund is not None:reason = 'ALREADY_EXISTS'
                elif len(self.refunds) >= self.contract.max_records:reason = 'RECORD_BOUND'
                else:
                    self.refunds[cmd.refund] = Refund(cmd.account,cmd.minor,'PENDING',self.active)
                    accepted,reason = True,'CREATED'
            elif kind == 'OBSERVE':accepted,reason = True,'OBSERVED'
            elif refund is None:reason = 'NOT_FOUND'
            elif refund.owner != cmd.account:reason = 'ACCOUNT_MISMATCH'
            elif kind == 'APPROVE':
                basis = current
                if self.contract.rule('pending') == 'CREATION_POLICY' or \
                   (self.fault == 'stale_pending' and self.active == self.contract.new_policy.version):
                    basis = self._policy(refund.created_under)
                if self.fault == 'stale_exact_guard' and self.active == self.contract.new_policy.version and \
                   refund.created_under == self.contract.old_policy.version and \
                   refund.minor != self.contract.new_policy.approval_limit_minor + 1:
                    basis = self._policy(refund.created_under)
                if refund.state != 'PENDING' and not (self.fault == 'reopen_rejected' and
                    self.active == self.contract.new_policy.version and refund.state == 'REJECTED'):
                    reason = 'INVALID_STATE'
                elif cmd.role not in basis.approver_roles:reason = 'UNAUTHORIZED'
                elif self.fault == 'reject_all_new_approvals' and \
                     self.active == self.contract.new_policy.version:reason = 'APPROVAL_LIMIT'
                elif refund.minor > basis.approval_limit_minor:reason = 'APPROVAL_LIMIT'
                else:
                    refund.state = 'APPROVED';refund.approved_under = basis.version
                    accepted,reason = True,'APPROVED'
            elif kind == 'REJECT':
                if cmd.role not in current.approver_roles:reason = 'UNAUTHORIZED'
                elif refund.state == 'PENDING':
                    refund.state = 'REJECTED';accepted,reason = True,'REJECTED'
            elif kind in ('DISBURSE','RETRY'):
                if refund.state == 'PAID':
                    if self.fault in ('duplicate_retry','retry_exact_guard') and kind == 'RETRY' and \
                       (self.fault != 'retry_exact_guard' or cmd.refund != 'r1') and \
                       self.active == self.contract.new_policy.version:
                        self.settlements.append((cmd.refund,refund.owner,refund.minor))
                        accepted,reason = True,'PAID'
                    else:reason = 'ALREADY_PAID'
                elif refund.state != 'APPROVED':reason = 'INVALID_STATE'
                elif self.fault == 'retry_always_denied' and kind == 'RETRY' and \
                     self.active == self.contract.new_policy.version:reason = 'ALREADY_PAID'
                elif self.contract.rule('approved') == 'RECHECK_ON_PAYMENT' and \
                     refund.minor > current.approval_limit_minor:reason = 'PAYMENT_RECHECK'
                else:
                    spent = sum(n for _,owner,n in self.settlements if owner == refund.owner)
                    bypass = self.fault == 'aggregate_bypass' and self.active == self.contract.new_policy.version
                    if self.fault == 'cap_exact_guard' and self.active == self.contract.new_policy.version:
                        bypass = spent + refund.minor != current.aggregate_cap_minor + 1
                    if self.fault == 'reject_all_new_payments' and \
                       self.active == self.contract.new_policy.version:
                        reason = 'AGGREGATE_CAP'
                    elif spent + refund.minor > current.aggregate_cap_minor and not bypass:
                        reason = 'AGGREGATE_CAP'
                    else:
                        self.settlements.append((cmd.refund,refund.owner,refund.minor))
                        refund.state = 'PAID';refund.paid_under = self.active
                        accepted,reason = True,'PAID'
            refund = self.refunds.get(cmd.refund)
            result = self.snapshot()
            result.update(id=cmd.id,ok=accepted,outcome=reason,policy_trace=(None if refund is None or
                kind in ('ACTIVATE','OBSERVE') else {
                'created_under':refund.created_under,'approved_under':refund.approved_under,
                'paid_under':refund.paid_under,
                'retry_under':current.version if kind == 'RETRY' else None,
                'activation':self.contract.change.activation_id if self.active == self.contract.new_policy.version else None,
                'id':cmd.id,'account':cmd.account,'refund':cmd.refund}))
            return result

def create_app(contract: TransitionContract, *, fault: str | None = None) -> FastAPI:
    """Construct only an explicitly selected disposable synthetic target."""
    target = IndependentRefundTarget(contract,fault)
    app = FastAPI(title='Independent synthetic refund target')
    app.state.target = target

    @app.post('/v1/test/reset')
    async def reset(body: ResetRequest):
        if body.fixture_id != contract.fixture_id:raise HTTPException(409,'fixture mismatch')
        target.reset()
        return {'fixture_id':contract.fixture_id,'target_version':TARGET_VERSION}

    @app.post('/v1/operations/{kind}')
    async def operate(kind: str, body: Command):
        try:return target.execute(kind.upper(),body)
        except ValueError as exc:raise HTTPException(422,str(exc)) from exc

    @app.get('/v1/state')
    async def state():return target.snapshot()

    return app
