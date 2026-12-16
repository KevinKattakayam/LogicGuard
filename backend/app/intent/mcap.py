"""Experimental, advisory clarification planning over finite reference outcomes.

No result from this module is an approval, candidate observation or gate input.
"""
from __future__ import annotations

from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

from backend.app.contracts.models import TransitionClause, TransitionContract, TypedOperation
from backend.app.reference.model import ReferenceModel
from backend.app.orchestration.subscription_experiment import (
    MembershipOperation, MembershipPolicy, MembershipReference,
)

MAX_WORLDS = 8
MAX_CASES = 8
MAX_QUESTIONS = 8


def _identity(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _reference_identity(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _outcome(observation: dict) -> tuple:
    """The declared observable relation; internal model state is excluded."""
    return (observation['accepted'], observation['reason'], observation['status'],
            observation['approval_policy'], observation['payout_policy'],
            tuple(observation['ledger']))


def analyze_catalogue(worlds: list[dict], cases: list[str], questions: list[dict],
                      max_subsets: int = 255) -> dict:
    """Find the lexicographically first minimum question set for distinct vectors.

    A question distinguishes two worlds only if their declared answers differ.
    Partial observations are never used to assert outcome equivalence or optimality.
    """
    if not 1 <= len(worlds) <= MAX_WORLDS or not 1 <= len(cases) <= MAX_CASES or len(questions) > MAX_QUESTIONS:
        raise ValueError('catalogue size outside supported bounds')
    if type(max_subsets) is not int or not 1 <= max_subsets <= 256:
        raise ValueError('subset budget outside supported bounds')
    ids = [world['id'] for world in worlds]
    if (len(set(ids)) != len(ids) or len(set(cases)) != len(cases) or
            len({q['id'] for q in questions}) != len(questions)):
        raise ValueError('duplicate catalogue identity')
    if any(not isinstance(x, str) or not x for x in ids + cases):
        raise ValueError('invalid catalogue identity')
    if any(set(world['outcomes']) != set(cases) for world in worlds):
        raise ValueError('each interpretation must declare every case, including missing observations')
    if any(set(q['answers']) != set(ids) or not isinstance(q.get('id'), str) or not q['id'] or
           any(not isinstance(a, str) or not a for a in q['answers'].values()) for q in questions):
        raise ValueError('question must assign one supported answer to every interpretation')

    case_rows = []
    for case in cases:
        values = [world['outcomes'][case] for world in worlds]
        if any(value == 'UNSUPPORTED' for value in values):
            state = 'UNSUPPORTED'
        elif any(value is None for value in values):
            state = 'INSUFFICIENT_INFORMATION'
        elif any(value == 'NOT_APPLICABLE' for value in values):
            state = 'NOT_APPLICABLE' if all(value == 'NOT_APPLICABLE' for value in values) else 'INSUFFICIENT_INFORMATION'
        else:
            state = 'STABLE' if all(value == values[0] for value in values) else 'INTERPRETATION_DEPENDENT'
        case_rows.append({'case_id': case, 'classification': state,
                          'outcomes': {world['id']: world['outcomes'][case] for world in worlds}})

    complete = all(row['classification'] in ('STABLE', 'INTERPRETATION_DEPENDENT', 'NOT_APPLICABLE') for row in case_rows)
    groups: dict[str, list[str]] = {}
    if complete:
        for world in worlds:
            vector = [world['outcomes'][case] for case in cases]
            groups.setdefault(json.dumps(vector, sort_keys=True), []).append(world['id'])
    outcome_groups = [{'interpretation_ids': sorted(members), 'vector': json.loads(vector)}
                      for vector, members in sorted(groups.items())]

    # Only distinct fully observed vectors require a separating question.
    vectors = {world['id']: tuple(json.dumps(world['outcomes'][case], sort_keys=True) for case in cases)
               for world in worlds} if complete else {}
    relevant = {pair for pair in combinations(sorted(ids), 2) if vectors[pair[0]] != vectors[pair[1]]} if complete else set()
    ordered = sorted(questions, key=lambda q: q['id'])
    separated = {q['id']: {pair for pair in relevant if q['answers'][pair[0]] != q['answers'][pair[1]]}
                 for q in ordered}
    resolvable = set().union(*separated.values()) if separated else set()
    unresolved = relevant - resolvable

    examined = 0
    minimum: tuple[str, ...] | None = None
    tied_minima = 0
    budget_exhausted = False
    if complete:
        for size in range(len(ordered) + 1):
            for subset in combinations((q['id'] for q in ordered), size):
                if examined >= max_subsets:
                    budget_exhausted = True
                    break
                examined += 1
                covered = set().union(*(separated[q] for q in subset)) if subset else set()
                if resolvable <= covered:
                    if minimum is None:
                        minimum = subset
                    tied_minima += 1
            if budget_exhausted or minimum is not None:
                break

    def schedule(order: list[str]) -> list[str]:
        selected = []
        covered: set[tuple[str, str]] = set()
        for question in order:
            if resolvable <= covered:
                break
            selected.append(question)
            covered |= separated[question]
        return selected

    first_order = [q['id'] for q in questions]
    fixed_relevant = sorted(first_order, key=lambda q: (-len(separated[q]), q))
    greedy = []
    remaining = set(resolvable)
    while remaining:
        ranked = sorted((q for q in separated if q not in greedy),
                        key=lambda q: (-len(separated[q] & remaining), q))
        if not ranked or not separated[ranked[0]] & remaining:
            break
        greedy.append(ranked[0]); remaining -= separated[ranked[0]]

    status = ('INCOMPLETE_OBSERVATIONS' if not complete else
              'BUDGET_EXHAUSTED' if budget_exhausted else
              'UNRESOLVED_DISTINCTION' if unresolved else 'OPTIMAL_WITHIN_CATALOGUE')
    return {'schema_version': 1, 'kind': 'EXPERIMENTAL_MCAP', 'release_authority': False,
            'candidate_executed': False, 'signed_evidence': False,
            'observable_fields': ['accepted', 'reason', 'record_status',
                                  'approval_policy', 'payout_policy', 'ledger'],
            'catalogue_identity': _identity({'worlds': worlds, 'cases': cases, 'questions': questions}),
            'interpretations': [{'id': world['id'], 'assumptions': world.get('assumptions', {})} for world in worlds],
            'cases': case_rows, 'outcome_groups': outcome_groups,
            'questions': questions, 'planning': {'status': status,
                'minimum_question_ids': list(minimum) if minimum is not None else None,
                'tied_minimum_set_count': tied_minima if not budget_exhausted and complete else None,
                'relevant_pair_count': len(relevant), 'unresolved_pairs': sorted(unresolved),
                'subsets_examined': examined, 'subset_budget': max_subsets,
                'baselines': {'original_order': schedule(first_order) if complete else None,
                              'fixed_relevant': schedule(fixed_relevant) if complete else None,
                              'greedy_new_pairs': greedy if complete else None}},
            'limitation': 'Optimality is only over these finite authored examples, observations and questions. '
                          'Reference expectations do not approve policy or verify an application.'}


def refund_catalogue(change: dict, max_subsets: int = 255) -> dict:
    """Four supported clause combinations, two bounded activation histories."""
    draft = TransitionContract.model_validate_json(json.dumps(change['request']['draft_contract']))
    old, new = draft.old_policy, draft.new_policy
    pending_amount = min(max(1, min(old.approval_limit_minor, new.approval_limit_minor) + 1),
                         max(old.approval_limit_minor, new.approval_limit_minor))
    approved_amount = min(old.approval_limit_minor, new.aggregate_cap_minor,
                          max(1, new.approval_limit_minor + 1))
    def operation(kind: str, index: int, amount: int | None = None) -> TypedOperation:
        return TypedOperation(kind=kind, operation_id=f'mcap-{index}', account_id='a1',
                              refund_id='sys' if kind == 'ACTIVATE' else 'r1',
                              amount_minor=amount, actor_role='approver' if kind == 'APPROVE' else None)
    histories = {
        'PENDING_AT_ACTIVATION': (operation('CREATE', 1, pending_amount), operation('ACTIVATE', 2), operation('APPROVE', 3)),
        'APPROVED_BEFORE_ACTIVATION': (operation('CREATE', 1, approved_amount), operation('APPROVE', 2),
                                       operation('ACTIVATE', 3), operation('DISBURSE', 4)),
    }
    worlds = []
    for pending in ('ACTIVE_POLICY', 'CREATION_POLICY'):
        for approved in ('PRESERVE_APPROVAL', 'RECHECK_ON_PAYMENT'):
            clauses = tuple(TransitionClause(subject=c.subject,
                rule=pending if c.subject == 'pending' else approved if c.subject == 'approved' else c.rule)
                for c in draft.clauses)
            contract = draft.model_copy(update={'clauses': clauses})
            outcomes = {}
            for case_id, operations in histories.items():
                model = ReferenceModel(contract, simulation=True)
                final = None
                for action in operations:
                    final = model.apply(action)
                record = next((r for r in final.records if r.refund_id == 'r1'), None)
                outcomes[case_id] = _outcome({'accepted': final.accepted, 'reason': final.reason,
                    'status': record.status if record else None,
                    'approval_policy': record.approval_policy if record else None,
                    'payout_policy': record.payout_policy if record else None,
                    'ledger': [list(entry) for entry in final.ledger]})
            worlds.append({'id': f'refund:{pending}:{approved}',
                           'assumptions': {'pending': pending, 'approved': approved}, 'outcomes': outcomes})
    questions = [{'id': field, 'answers': {w['id']: w['assumptions'][field] for w in worlds}}
                 for field in ('pending', 'approved')]
    result = analyze_catalogue(worlds, list(histories), questions, max_subsets)
    reference_identity = _reference_identity(Path(__file__).parents[1] / 'reference/model.py')
    result['catalogue_identity'] = _identity({'analysis': result['catalogue_identity'],
        'change_id': change['id'], 'revision': change['revision'],
        'contract_hash': draft.authority_hash(), 'reference_identity': reference_identity})
    result.update({'domain': 'SYNTHETIC_REFUND', 'change_id': change['id'],
                   'revision': change['revision'], 'source_hashes': [s['content_hash'] for s in change['request'].get('sources', [])],
                   'policy_identities': [old.content_hash(), new.content_hash()],
                   'reference_semantics_identity': reference_identity,
                   'reference_case_inputs': {key: [op.model_dump(mode='json', exclude_none=True) for op in ops]
                                             for key, ops in histories.items()},
                   'contract_status': change['state'], 'interpretation_status': 'PROPOSED_NOT_APPROVED'})
    return result


def subscription_catalogue(previous_grace_days: int = 7, proposed_grace_days: int = 2,
                           max_subsets: int = 255) -> dict:
    if type(previous_grace_days) is not int or type(proposed_grace_days) is not int or not 0 <= previous_grace_days <= 30 or not 0 <= proposed_grace_days <= 30:
        raise ValueError('grace days must be integers from 0 through 30')
    old = MembershipPolicy(version='previous', grace_days=previous_grace_days)
    new = MembershipPolicy(version='proposed', grace_days=proposed_grace_days)
    histories = {'EXISTING_AT_NEW_GRACE_EDGE': (
        MembershipOperation(kind='CREATE', day=0, plan='PLUS', term_days=10),
        MembershipOperation(kind='ACTIVATE', day=11),
        MembershipOperation(kind='CHECK', day=10 + min(previous_grace_days, proposed_grace_days) + 1))}
    worlds = []
    for rule in ('ACTIVE_POLICY', 'CREATION_POLICY'):
        outcomes = {}
        for case_id, operations in histories.items():
            model = MembershipReference(old, new, rule)
            final = None
            for action in operations:
                final = model.apply(action)
            outcomes[case_id] = (final['decision'], final['reason'], final['status'],
                                 final['paid_through_day'])
        worlds.append({'id': f'subscription:{rule}', 'assumptions': {'existing': rule},
                       'outcomes': outcomes})
    question = {'id': 'existing', 'answers': {w['id']: w['assumptions']['existing'] for w in worlds}}
    result = analyze_catalogue(worlds, list(histories), [question], max_subsets)
    reference_identity = _reference_identity(Path(__file__).parents[1] / 'orchestration/subscription_experiment.py')
    result['catalogue_identity'] = _identity({'analysis': result['catalogue_identity'],
        'previous_policy': old.content_hash(), 'proposed_policy': new.content_hash(),
        'reference_identity': reference_identity})
    result.update({'domain': 'EXPERIMENTAL_SUBSCRIPTION_REFERENCE_ONLY',
                   'previous_policy_identity': old.content_hash(),
                   'proposed_policy_identity': new.content_hash(),
                   'reference_semantics_identity': reference_identity,
                   'reference_case_inputs': {key: [op.model_dump(mode='json', exclude_none=True) for op in ops]
                                             for key, ops in histories.items()},
                   'interpretation_status': 'PROPOSED_NOT_APPROVED'})
    return result
