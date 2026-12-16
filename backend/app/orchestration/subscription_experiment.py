"""Bounded, reference-only subscription policy comparison; never release evidence."""
from __future__ import annotations
from typing import Literal
from pydantic import Field
from backend.app.contracts.models import StrictModel


class MembershipPolicy(StrictModel):
    version: str
    grace_days: int = Field(ge=0, le=30)


class MembershipOperation(StrictModel):
    kind: Literal['CREATE', 'ACTIVATE', 'CHECK', 'RENEW', 'EXPIRE']
    day: int = Field(ge=0, le=3650)
    plan: Literal['BASIC', 'PLUS'] | None = None
    term_days: int | None = Field(default=None, ge=1, le=365)


class MembershipReference:
    def __init__(self, previous: MembershipPolicy, proposed: MembershipPolicy,
                 rule: Literal['ACTIVE_POLICY', 'CREATION_POLICY']):
        if rule not in ('ACTIVE_POLICY', 'CREATION_POLICY'):
            raise ValueError('unsupported interpretation')
        self.previous, self.proposed, self.active, self.rule = previous, proposed, previous, rule
        self.plan = self.status = self.creation_policy = self.paid_through = None
        self.last_day, self.activated = 0, False

    def governing(self) -> MembershipPolicy:
        return self.creation_policy if self.rule == 'CREATION_POLICY' and self.creation_policy else self.active

    def apply(self, op: MembershipOperation) -> dict:
        if op.day < self.last_day: raise ValueError('days must be monotonic')
        if op.kind == 'CREATE':
            if self.status is not None or op.plan is None or op.term_days is None:
                raise ValueError('CREATE requires plan and term and may occur once')
        elif op.plan is not None: raise ValueError('plan only applies to CREATE')
        if op.kind == 'RENEW':
            if self.status is None or op.term_days is None: raise ValueError('RENEW requires subscription and term')
        elif op.kind != 'CREATE' and op.term_days is not None: raise ValueError('term only applies to CREATE or RENEW')
        if op.kind in ('CHECK', 'EXPIRE') and self.status is None: raise ValueError('subscription missing')
        if op.kind == 'ACTIVATE' and self.activated: raise ValueError('only one activation supported')
        self.last_day = op.day
        decision, reason, eligible = 'APPLIED', op.kind, None
        if op.kind == 'ACTIVATE':
            self.active, self.activated = self.proposed, True
        elif op.kind == 'CREATE':
            self.plan, self.status, self.creation_policy = op.plan, 'ACTIVE', self.active
            self.paid_through = op.day + op.term_days
        elif op.kind == 'RENEW':
            self.paid_through = max(self.paid_through, op.day) + op.term_days
            self.status = 'ACTIVE'
        elif op.kind == 'EXPIRE':
            if self.status == 'EXPIRED':
                decision, reason = 'NO_CHANGE', 'ALREADY_EXPIRED'
            elif op.day > self.paid_through + self.governing().grace_days:
                self.status = 'EXPIRED'
            else: decision, reason = 'NO_CHANGE', 'NOT_PAST_DEADLINE'
        elif op.kind == 'CHECK':
            eligible = self.plan == 'PLUS' and self.status == 'ACTIVE' and op.day <= self.paid_through + self.governing().grace_days
            decision = 'ALLOW' if eligible else 'DENY'
            reason = 'ENTITLED' if eligible else 'BASIC_PLAN' if self.plan == 'BASIC' else 'EXPIRED' if self.status == 'EXPIRED' else 'GRACE_ENDED'
        return {'kind': op.kind, 'day': op.day, 'decision': decision, 'reason': reason,
                'eligible': eligible, 'status': self.status, 'plan': self.plan,
                'paid_through_day': self.paid_through, 'active_policy': self.active.version,
                'creation_policy': self.creation_policy.version if self.creation_policy else None,
                'governing_policy': self.governing().version if self.status else None}


def compare_membership_policies(previous_grace_days: int = 7, proposed_grace_days: int = 2,
                                existing_rule: Literal['ACTIVE_POLICY', 'CREATION_POLICY'] = 'ACTIVE_POLICY') -> dict:
    if type(previous_grace_days) is not int or type(proposed_grace_days) is not int or not 0 <= previous_grace_days <= 30 or not 0 <= proposed_grace_days <= 30:
        raise ValueError('grace days must be integers from 0 through 30')
    if existing_rule not in ('ACTIVE_POLICY', 'CREATION_POLICY'): raise ValueError('unsupported interpretation')
    old, new = MembershipPolicy(version='previous', grace_days=previous_grace_days), MembershipPolicy(version='proposed', grace_days=proposed_grace_days)
    def op(kind, day, **kw): return MembershipOperation(kind=kind, day=day, **kw)
    create = op('CREATE', 0, plan='PLUS', term_days=10)
    activate = op('ACTIVATE', 11)
    cases = (
        ('EXISTING_WITHIN_NEW_GRACE', (create, activate, op('CHECK', 12)), existing_rule),
        ('EXISTING_OUTSIDE_NEW_GRACE', (create, activate, op('CHECK', 13)), existing_rule),
        ('CREATION_POLICY_EXISTING', (create, activate, op('CHECK', 13)), 'CREATION_POLICY'),
        ('NEW_AFTER_ACTIVATION', (activate, op('CREATE', 11, plan='PLUS', term_days=10), op('CHECK', 24)), existing_rule),
        ('BASIC_PROTECTED', (op('CREATE', 0, plan='BASIC', term_days=10), activate, op('CHECK', 12)), existing_rule),
        ('RENEWAL_RESTORES_ACCESS', (create, activate, op('RENEW', 13, term_days=30), op('CHECK', 14)), existing_rule),
        ('EXPLICIT_EXPIRY', (create, activate, op('EXPIRE', 13), op('CHECK', 13)), existing_rule),
    )
    rows = []
    for case_id, operations, rule in cases:
        def run(policy):
            model = MembershipReference(old, policy, rule)
            steps = [model.apply(operation) for operation in operations]
            return {'steps': steps, 'final': steps[-1]}
        previous, proposed = run(old), run(new)
        changed = previous['final']['decision'] != proposed['final']['decision']
        rows.append({'case_id': case_id, 'interpretation': rule,
                     'operations': [x.model_dump(mode='json', exclude_none=True) for x in operations],
                     'previous': previous, 'proposed': proposed, 'outcome_changed': changed,
                     'classification': 'CHANGED' if changed else 'PRESERVED'})
    return {'schema_version': 1, 'scope': 'EXPERIMENTAL_SUBSCRIPTION_REFERENCE_V1',
            'release_authority': False, 'candidate_executed': False, 'signed_evidence': False,
            'replay_status': 'NOT_APPLICABLE_REFERENCE_ONLY',
            'previous_policy': old.model_dump(mode='json'), 'proposed_policy': new.model_dump(mode='json'),
            'previous_policy_identity': old.content_hash(), 'proposed_policy_identity': new.content_hash(),
            'existing_interpretation': existing_rule, 'case_count': len(rows),
            'reference_operation_count': sum(2 * len(x['operations']) for x in rows),
            'cases': rows,
            'limitations': ['Author-created semantics; independent human review pending.',
                            'Reference expectations only: no candidate, approval, replay, signed evidence or release verdict.',
                            'Seven fixed histories; no billing, concurrency or external subscriptions.']}
