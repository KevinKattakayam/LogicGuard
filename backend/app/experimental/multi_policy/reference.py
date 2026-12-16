"""Independent immutable-state oracle for the declared experimental history grammar."""
from .models import (PolicyHistorySpec, HistoryStep, ActivationRecord, RefundRecord,
                     Settlement, TemporalObservation)


class MultiPolicyReference:
    def __init__(self, spec: PolicyHistorySpec):
        self.spec = spec
        self.active = spec.base_contract.old_policy.version
        self.active_activation = 'INITIAL'
        self.visited = {self.active}
        self.activations: list[ActivationRecord] = []
        self.records: dict[str, RefundRecord] = {}
        self.ledger: dict[str, Settlement] = {}
        self.count = 0

    def apply(self, step: HistoryStep) -> TemporalObservation:
        self.count += 1
        if self.count > self.spec.base_contract.max_actions:
            raise ValueError('reference action bound exceeded')
        accepted, reason = False, 'INVALID_STATE'
        if event := step.activation:
            edge = (event.from_policy, event.to_policy, event.kind)
            if event.from_policy != self.active or edge not in {
                    (x.source,x.target,x.kind) for x in self.spec.edges}:
                raise ValueError('unsupported policy transition')
            if event.kind == 'ROLLBACK' and event.to_policy not in self.visited:
                raise ValueError('rollback target was never active')
            if event.kind == 'ACTIVATE' and event.to_policy in self.visited:
                raise ValueError('reactivation requires explicit rollback')
            target = self.spec.policy(event.to_policy)
            self.active = target.version
            self.active_activation = event.event_id
            self.visited.add(target.version)
            self.activations.append(ActivationRecord(event_id=event.event_id,
                from_policy=event.from_policy,to_policy=event.to_policy,kind=event.kind,
                policy_content_hash=target.content_hash()))
            accepted, reason = True, 'ROLLED_BACK' if event.kind == 'ROLLBACK' else 'ACTIVATED'
        else:
            op = step.operation
            current = self.spec.policy(self.active)
            rec = self.records.get(op.refund_id)
            if op.kind == 'OBSERVE':
                accepted,reason = True,'OBSERVED'
            elif op.kind == 'CREATE':
                if op.amount_minor is None or op.amount_minor <= 0:reason = 'INVALID_AMOUNT'
                elif rec is not None:reason = 'ALREADY_EXISTS'
                elif len(self.records) >= self.spec.base_contract.max_records:reason = 'RECORD_BOUND'
                else:
                    self.records[op.refund_id] = RefundRecord(refund_id=op.refund_id,
                        account_id=op.account_id,amount_minor=op.amount_minor,status='PENDING',
                        creation_policy=self.active,creation_activation=self.active_activation)
                    accepted,reason = True,'CREATED'
            elif rec is None:reason = 'NOT_FOUND'
            elif rec.account_id != op.account_id:reason = 'ACCOUNT_MISMATCH'
            elif op.kind == 'APPROVE':
                basis = current if self.spec.base_contract.rule('pending') == 'ACTIVE_POLICY' else \
                    self.spec.policy(rec.creation_policy)
                if rec.status != 'PENDING':reason = 'INVALID_STATE'
                elif op.actor_role not in basis.approver_roles:reason = 'UNAUTHORIZED'
                elif rec.amount_minor > basis.approval_limit_minor:reason = 'APPROVAL_LIMIT'
                else:
                    self.records[op.refund_id] = rec.model_copy(update={'status':'APPROVED',
                        'approval_policy':basis.version,'approval_activation':self.active_activation})
                    accepted,reason = True,'APPROVED'
            elif op.kind == 'REJECT':
                if op.actor_role not in current.approver_roles:reason = 'UNAUTHORIZED'
                elif rec.status == 'PENDING':
                    self.records[op.refund_id] = rec.model_copy(update={'status':'REJECTED'})
                    accepted,reason = True,'REJECTED'
            elif op.kind in ('DISBURSE','RETRY'):
                spent = sum(x.amount_minor for x in self.ledger.values() if x.account_id == op.account_id)
                if rec.status == 'PAID':reason = 'ALREADY_PAID'
                elif rec.status != 'APPROVED':reason = 'INVALID_STATE'
                elif self.spec.base_contract.rule('approved') == 'RECHECK_ON_PAYMENT' and \
                     rec.amount_minor > current.approval_limit_minor:reason = 'PAYMENT_RECHECK'
                elif spent + rec.amount_minor > current.aggregate_cap_minor:reason = 'AGGREGATE_CAP'
                else:
                    self.ledger[op.refund_id] = Settlement(refund_id=op.refund_id,
                        account_id=op.account_id,amount_minor=rec.amount_minor,
                        payout_policy=self.active,payout_activation=self.active_activation)
                    self.records[op.refund_id] = rec.model_copy(update={'status':'PAID',
                        'payout_policy':self.active,'payout_activation':self.active_activation})
                    accepted,reason = True,'PAID'
            else:raise ValueError('unsupported business operation')
        return TemporalObservation(step_id=step.step_id,accepted=accepted,reason=reason,
            active_policy=self.active,active_policy_hash=self.spec.policy(self.active).content_hash(),
            active_activation=self.active_activation,activation_history=tuple(self.activations),
            records=tuple(self.records[k] for k in sorted(self.records)),
            ledger=tuple(self.ledger[k] for k in sorted(self.ledger)))
