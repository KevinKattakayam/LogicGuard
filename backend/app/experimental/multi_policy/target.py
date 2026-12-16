"""Separately implemented mutable synthetic target; constructor-only authored faults."""
from dataclasses import dataclass
from .models import (PolicyHistorySpec, HistoryStep, ActivationRecord, RefundRecord,
                     Settlement, TemporalObservation)

MODES = ('correct','stale_after_rollback','ledger_loss_rollback','retry_epoch_reset',
         'rewrite_provenance_rollback','stale_pending_v2')


@dataclass
class _Refund:
    account: str
    amount: int
    state: str
    created_policy: str
    created_event: str
    approved_policy: str | None = None
    approved_event: str | None = None
    paid_policy: str | None = None
    paid_event: str | None = None


class MultiPolicyTarget:
    def __init__(self, spec: PolicyHistorySpec, mode: str = 'correct'):
        if mode not in MODES:raise ValueError('unknown synthetic target mode')
        self.spec,self.mode = spec,mode
        self.current = spec.base_contract.old_policy.version
        self.current_event = 'INITIAL'
        self.seen = {self.current}
        self.events: list[ActivationRecord] = []
        self.refunds: dict[str,_Refund] = {}
        self.settlements: list[Settlement] = []
        self.count = 0

    def execute(self, step: HistoryStep) -> TemporalObservation:
        self.count += 1
        if self.count > self.spec.base_contract.max_actions:
            raise ValueError('target action bound exceeded')
        ok,code = False,'INVALID_STATE'
        if step.activation is not None:
            activation = step.activation
            if activation.from_policy != self.current or not any(
                edge.source == activation.from_policy and edge.target == activation.to_policy and
                edge.kind == activation.kind for edge in self.spec.edges):
                raise ValueError('unmapped activation')
            if activation.kind == 'ROLLBACK' and activation.to_policy not in self.seen:
                raise ValueError('rollback to unseen policy')
            if activation.kind == 'ACTIVATE' and activation.to_policy in self.seen:
                raise ValueError('repeated activation must be rollback')
            target_policy = self.spec.policy(activation.to_policy)
            self.current,self.current_event = target_policy.version,activation.event_id
            self.seen.add(self.current)
            self.events.append(ActivationRecord(event_id=activation.event_id,
                from_policy=activation.from_policy,to_policy=activation.to_policy,
                kind=activation.kind,policy_content_hash=target_policy.content_hash()))
            if activation.kind == 'ROLLBACK':
                if self.mode == 'ledger_loss_rollback':self.settlements.clear()
                if self.mode == 'rewrite_provenance_rollback':
                    for refund in self.refunds.values():
                        refund.created_policy = self.current
                        refund.created_event = self.current_event
                        if refund.approved_policy is not None:
                            refund.approved_policy,refund.approved_event = self.current,self.current_event
                        if refund.paid_policy is not None:
                            refund.paid_policy,refund.paid_event = self.current,self.current_event
                    self.settlements = [item.model_copy(update={'payout_policy':self.current,
                        'payout_activation':self.current_event}) for item in self.settlements]
            ok,code = True,'ROLLED_BACK' if activation.kind == 'ROLLBACK' else 'ACTIVATED'
        else:
            command = step.operation
            policy = self.spec.policy(self.current)
            refund = self.refunds.get(command.refund_id)
            if command.kind == 'OBSERVE':ok,code = True,'OBSERVED'
            elif command.kind == 'CREATE':
                if command.amount_minor is None or command.amount_minor < 1:code = 'INVALID_AMOUNT'
                elif refund:code = 'ALREADY_EXISTS'
                elif len(self.refunds) >= self.spec.base_contract.max_records:code = 'RECORD_BOUND'
                else:
                    self.refunds[command.refund_id] = _Refund(command.account_id,command.amount_minor,
                        'PENDING',self.current,self.current_event)
                    ok,code = True,'CREATED'
            elif refund is None:code = 'NOT_FOUND'
            elif refund.account != command.account_id:code = 'ACCOUNT_MISMATCH'
            elif command.kind == 'APPROVE':
                basis = policy
                if self.spec.base_contract.rule('pending') == 'CREATION_POLICY':
                    basis = self.spec.policy(refund.created_policy)
                if self.mode == 'stale_after_rollback' and self.events and self.events[-1].kind == 'ROLLBACK':
                    basis = self.spec.policy(self.events[-1].from_policy)
                if self.mode == 'stale_pending_v2' and self.current == self.spec.base_contract.new_policy.version:
                    basis = self.spec.policy(refund.created_policy)
                if refund.state != 'PENDING':code = 'INVALID_STATE'
                elif command.actor_role not in basis.approver_roles:code = 'UNAUTHORIZED'
                elif refund.amount > basis.approval_limit_minor:code = 'APPROVAL_LIMIT'
                else:
                    refund.state,refund.approved_policy,refund.approved_event = 'APPROVED',basis.version,self.current_event
                    ok,code = True,'APPROVED'
            elif command.kind == 'REJECT':
                if command.actor_role not in policy.approver_roles:code = 'UNAUTHORIZED'
                elif refund.state == 'PENDING':refund.state = 'REJECTED';ok,code = True,'REJECTED'
            elif command.kind in ('DISBURSE','RETRY'):
                spent = sum(x.amount_minor for x in self.settlements if x.account_id == command.account_id)
                if refund.state == 'PAID':
                    if self.mode == 'retry_epoch_reset' and command.kind == 'RETRY' and \
                       self.events and self.events[-1].kind == 'ROLLBACK':
                        self.settlements.append(Settlement(refund_id=command.refund_id,
                            account_id=command.account_id,amount_minor=refund.amount,
                            payout_policy=self.current,payout_activation=self.current_event))
                        refund.paid_policy,refund.paid_event = self.current,self.current_event
                        ok,code = True,'PAID'
                    else:code = 'ALREADY_PAID'
                elif refund.state != 'APPROVED':code = 'INVALID_STATE'
                elif self.spec.base_contract.rule('approved') == 'RECHECK_ON_PAYMENT' and \
                     refund.amount > policy.approval_limit_minor:code = 'PAYMENT_RECHECK'
                elif spent + refund.amount > policy.aggregate_cap_minor:code = 'AGGREGATE_CAP'
                else:
                    self.settlements.append(Settlement(refund_id=command.refund_id,
                        account_id=command.account_id,amount_minor=refund.amount,
                        payout_policy=self.current,payout_activation=self.current_event))
                    refund.state,refund.paid_policy,refund.paid_event = 'PAID',self.current,self.current_event
                    ok,code = True,'PAID'
            else:raise ValueError('unsupported business command')
        records = tuple(RefundRecord(refund_id=rid,account_id=r.account,amount_minor=r.amount,
            status=r.state,creation_policy=r.created_policy,creation_activation=r.created_event,
            approval_policy=r.approved_policy,approval_activation=r.approved_event,
            payout_policy=r.paid_policy,payout_activation=r.paid_event)
            for rid,r in sorted(self.refunds.items()))
        return TemporalObservation(step_id=step.step_id,accepted=ok,reason=code,
            active_policy=self.current,active_policy_hash=self.spec.policy(self.current).content_hash(),
            active_activation=self.current_event,activation_history=tuple(self.events),
            records=records,ledger=tuple(sorted(self.settlements,
                key=lambda x:(x.refund_id,x.account_id,x.amount_minor,x.payout_policy))))
