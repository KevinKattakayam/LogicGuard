"""Reference-backed comparison must stay bounded and non-authoritative."""
import json
from pathlib import Path

import pytest

from backend.app.orchestration.simulator import simulate_policy,explore_decision_boundaries


def change(old=1000000, new=430000):
    contract = json.loads((Path(__file__).parents[1] / 'examples' /
                           'approved_contract.json').read_text())
    contract['approval'] = {'status': 'DRAFT'}
    contract['old_policy']['approval_limit_minor'] = old
    contract['new_policy']['approval_limit_minor'] = new
    return {'id': 'change', 'revision': 3, 'state': 'DRAFT',
            'request': {'draft_contract': contract}}


def case(result, ident):
    return next(x for x in result['cases'] if x['case_id'] == ident)


def test_reduction_fresh_and_pending_active_policy():
    result = simulate_policy(change(), 430001, 'ACTIVE_POLICY')
    assert result['release_authority'] is False and result['candidate_executed'] is False
    fresh = case(result, 'FRESH_ORDER')
    pending = case(result, 'PENDING_AT_ACTIVATION')
    assert fresh['previous']['decision'] == 'APPROVED'
    assert fresh['proposed']['decision'] == 'APPROVAL_LIMIT'
    assert pending['previous']['decision'] == 'APPROVED'
    assert pending['proposed']['decision'] == 'APPROVAL_LIMIT'
    assert pending['proposed']['steps'][1]['operation'] == 'ACTIVATE'


def test_creation_policy_preserves_pending_decision_and_increase_generalizes():
    held = simulate_policy(change(), 430001, 'CREATION_POLICY')
    assert case(held, 'PENDING_AT_ACTIVATION')['outcome_changed'] is False
    assert case(held, 'PENDING_AT_ACTIVATION')['proposed']['decision'] == 'APPROVED'
    raised = simulate_policy(change(430000, 1000000), 430001, 'ACTIVE_POLICY')
    assert case(raised, 'FRESH_ORDER')['previous']['decision'] == 'APPROVAL_LIMIT'
    assert case(raised, 'FRESH_ORDER')['proposed']['decision'] == 'APPROVED'


def test_speculative_limit_never_changes_authoritative_snapshot():
    source = change()
    result = simulate_policy(source, 640000, 'ACTIVE_POLICY', 650000)
    assert result['proposed_limit_minor'] == 650000
    assert result['proposed_limit_is_authoritative'] is False
    assert source['request']['draft_contract']['new_policy']['approval_limit_minor'] == 430000
    assert case(result, 'FRESH_ORDER')['proposed']['decision'] == 'APPROVED'


@pytest.mark.parametrize('amount,rule,alternative', [
    (0, 'ACTIVE_POLICY', None), (10**12+1, 'ACTIVE_POLICY', None),
    (100, 'UNKNOWN', None), (100, 'ACTIVE_POLICY', 0),
])
def test_invalid_simulation_is_rejected(amount, rule, alternative):
    with pytest.raises(ValueError):
        simulate_policy(change(), amount, rule, alternative)


@pytest.mark.parametrize('old,new,changed', [
    (1000000,430000,3), (430000,1000000,3), (430000,430000,0),
])
def test_reference_boundary_matrix_uses_inclusive_thresholds(old,new,changed):
    result=explore_decision_boundaries(change(old,new),'ACTIVE_POLICY')
    assert result['release_authority'] is False
    assert result['candidate_executed'] is False
    assert result['boundary_amount_count']<=6
    assert result['reference_world_executions']<=24
    assert sum(row['cases'][0]['outcome_changed'] for row in result['rows'])==changed
    exact=next(row for row in result['rows'] if row['amount_minor']==old)
    assert exact['cases'][0]['previous']['accepted'] is True
    above=next(row for row in result['rows'] if row['amount_minor']==old+1)
    assert above['cases'][0]['previous']['accepted'] is False


def test_creation_policy_keeps_pending_decisions_at_boundaries():
    result=explore_decision_boundaries(change(),'CREATION_POLICY')
    assert all(not row['cases'][1]['outcome_changed'] for row in result['rows'])
