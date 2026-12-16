"""Bounded, non-authoritative policy comparisons using the existing reference model."""
from __future__ import annotations
import json

from backend.app.contracts.models import (PolicyChange, PolicySnapshot, TransitionClause,
    TransitionContract, TypedOperation)
from backend.app.reference.model import ReferenceModel


def simulate_policy(change: dict, amount_minor: int, pending_rule: str,
                    proposed_limit_minor: int | None = None) -> dict:
    if type(amount_minor) is not int or not 1 <= amount_minor <= 10**12:
        raise ValueError('amount_minor outside supported range')
    if proposed_limit_minor is not None and (type(proposed_limit_minor) is not int or
                                             not 1 <= proposed_limit_minor <= 10**12):
        raise ValueError('proposed_limit_minor outside supported range')
    if pending_rule not in ('ACTIVE_POLICY', 'CREATION_POLICY'):
        raise ValueError('unsupported pending approval interpretation')
    draft = TransitionContract.model_validate_json(json.dumps(change['request']['draft_contract']))
    proposed = (draft.new_policy if proposed_limit_minor is None else
                PolicySnapshot(version=f'{draft.new_policy.version}-simulation-{proposed_limit_minor}',
                    approval_limit_minor=proposed_limit_minor,
                    aggregate_cap_minor=draft.new_policy.aggregate_cap_minor,
                    approver_roles=draft.new_policy.approver_roles))
    clauses = tuple(TransitionClause(subject=c.subject,
                    rule=pending_rule if c.subject == 'pending' else c.rule) for c in draft.clauses)
    contract = TransitionContract.model_validate_json(draft.model_copy(update={
        'new_policy': proposed,
        'change': PolicyChange(from_version=draft.old_policy.version,
            to_version=proposed.version, activation_id=draft.change.activation_id),
        'clauses': clauses}).model_dump_json())

    def run(activate_before_create: bool, activate_before_approve: bool) -> dict:
        model = ReferenceModel(contract, simulation=True)
        steps = []
        def apply(kind: str, index: int, *, amount: int | None = None, role: str | None = None):
            observation = model.apply(TypedOperation(kind=kind, operation_id=f'sim-{index}',
                account_id='synthetic-account', refund_id='synthetic-refund',
                amount_minor=amount, actor_role=role))
            steps.append({'operation': kind, 'accepted': observation.accepted,
                          'reason': observation.reason, 'active_policy': observation.active_policy,
                          'record_status': next((r.status for r in observation.records
                              if r.refund_id == 'synthetic-refund'), None),
                          'approval_policy': observation.provenance.approval_policy
                              if observation.provenance else None})
        index = 1
        if activate_before_create:
            apply('ACTIVATE', index); index += 1
        apply('CREATE', index, amount=amount_minor); index += 1
        if activate_before_approve and not activate_before_create:
            apply('ACTIVATE', index); index += 1
        apply('APPROVE', index, role='approver')
        return {'steps': steps, 'decision': steps[-1]['reason'],
                'accepted': steps[-1]['accepted'],
                'approval_policy': steps[-1]['approval_policy']}

    cases = []
    for case_id, title, old_flags, new_flags in (
        ('FRESH_ORDER', 'New refund under each snapshot', (False, False), (True, False)),
        ('PENDING_AT_ACTIVATION', 'Pending refund when policy activates',
         (False, False), (False, True))):
        old = run(*old_flags)
        new = run(*new_flags)
        cases.append({'case_id': case_id, 'title': title,
                      'previous': old, 'proposed': new,
                      'outcome_changed': (old['accepted'], old['decision']) !=
                                         (new['accepted'], new['decision']),
                      'obligation_ids': ['pending']})
    return {'schema_version': 1, 'kind': 'REFERENCE_POLICY_SIMULATION',
            'release_authority': False, 'candidate_executed': False,
            'change_id': change['id'], 'revision': change['revision'],
            'source_policy_version': draft.old_policy.version,
            'proposed_policy_version': proposed.version,
            'source_limit_minor': draft.old_policy.approval_limit_minor,
            'proposed_limit_minor': proposed.approval_limit_minor,
            'proposed_limit_is_authoritative': proposed_limit_minor is None,
            'amount_minor': amount_minor, 'pending_rule': pending_rule,
            'approval_state': change['state'], 'cases': cases,
            'limitation': 'Reference-only synthetic expectations. They do not execute the candidate, '
                          'approve an interpretation, or satisfy release obligations.'}


def explore_decision_boundaries(change: dict, pending_rule: str,
                                proposed_limit_minor: int | None = None) -> dict:
    """At most six unique integer boundaries, with outcomes from the reference model."""
    draft = TransitionContract.model_validate_json(json.dumps(change['request']['draft_contract']))
    proposed = proposed_limit_minor if proposed_limit_minor is not None else draft.new_policy.approval_limit_minor
    if type(proposed) is not int or not 1 <= proposed <= 10**12:
        raise ValueError('proposed_limit_minor outside supported range')
    old = draft.old_policy.approval_limit_minor
    labels: dict[int, list[str]] = {}
    for name, limit in (('PREVIOUS', old), ('PROPOSED', proposed)):
        for suffix, amount in (('BELOW', limit-1), ('EXACT', limit), ('ABOVE', limit+1)):
            if 1 <= amount <= 10**12:
                labels.setdefault(amount, []).append(f'{name}_{suffix}')
    rows = []
    for amount in sorted(labels):
        evaluation = simulate_policy(change, amount, pending_rule, proposed_limit_minor)
        rows.append({'amount_minor': amount, 'boundary_labels': labels[amount],
                     'cases': [{'case_id': case['case_id'],
                                'previous': {'accepted': case['previous']['accepted'],
                                             'reason': case['previous']['decision']},
                                'proposed': {'accepted': case['proposed']['accepted'],
                                             'reason': case['proposed']['decision']},
                                'outcome_changed': case['outcome_changed']}
                               for case in evaluation['cases']]})
    return {'schema_version': 1, 'kind': 'REFERENCE_DECISION_BOUNDARIES',
            'release_authority': False, 'candidate_executed': False,
            'change_id': change['id'], 'revision': change['revision'],
            'pending_rule': pending_rule, 'previous_limit_minor': old,
            'proposed_limit_minor': proposed,
            'proposed_limit_is_authoritative': proposed_limit_minor is None,
            'boundary_amount_count': len(rows),
            'reference_world_executions': len(rows) * 4,
            'rows': rows,
            'limitation': 'At most six threshold amounts and 24 reference worlds. '
                          'These illustrative expectations are not candidate observations or release evidence.'}
