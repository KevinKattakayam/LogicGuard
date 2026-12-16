"""Author-created V6 case register and non-authoritative API boundary."""
import asyncio
import json
from pathlib import Path
import httpx
import pytest
from pydantic import ValidationError

from backend.app.orchestration.api import create_app
from backend.app.orchestration.subscription_experiment import (
    MembershipOperation, MembershipPolicy, MembershipReference, compare_membership_policies)

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = json.loads((ROOT / 'benchmarks/V6_CROSS_DOMAIN_PROTOCOL.json').read_text())


def test_frozen_authored_cases_and_fresh_reference_replay():
    first = compare_membership_policies()
    second = compare_membership_policies()
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)
    assert first['case_count'] == 7
    assert first['reference_operation_count'] <= 70
    assert first['candidate_executed'] is first['release_authority'] is first['signed_evidence'] is False
    rows = {x['case_id']: x for x in first['cases']}
    for expected in PROTOCOL['cases'][:7]:
        actual = rows[expected['id']]
        assert actual['previous']['final']['decision'] == expected['previous']
        assert actual['proposed']['final']['decision'] == expected['proposed']
        assert actual['classification'] == expected['classification']
        assert len(actual['previous']['steps']) == len(actual['operations'])
        assert len(actual['proposed']['steps']) == len(actual['operations'])
        assert all({'decision', 'governing_policy', 'status', 'paid_through_day', 'eligible'} <= step.keys()
                   for step in actual['previous']['steps'] + actual['proposed']['steps'])
    assert rows['EXISTING_OUTSIDE_NEW_GRACE']['proposed']['final']['governing_policy'] == 'proposed'
    assert rows['CREATION_POLICY_EXISTING']['proposed']['final']['governing_policy'] == 'previous'
    assert rows['EXPLICIT_EXPIRY']['proposed']['final']['status'] == 'EXPIRED'
    assert rows['RENEWAL_RESTORES_ACCESS']['proposed']['final']['paid_through_day'] == 43


def test_identical_policies_and_supported_interpretation():
    same = compare_membership_policies(2, 2)
    assert all(not x['outcome_changed'] for x in same['cases'])
    creation = compare_membership_policies(7, 2, 'CREATION_POLICY')
    assert next(x for x in creation['cases'] if x['case_id'] == 'EXISTING_OUTSIDE_NEW_GRACE')['proposed']['final']['decision'] == 'ALLOW'
    newly_created = next(x for x in creation['cases'] if x['case_id'] == 'NEW_AFTER_ACTIVATION')
    assert newly_created['proposed']['final']['decision'] == 'DENY'
    assert newly_created['proposed']['final']['creation_policy'] == 'proposed'
    assert newly_created['proposed']['final']['governing_policy'] == 'proposed'
    preserved_expiry = next(x for x in creation['cases'] if x['case_id'] == 'EXPLICIT_EXPIRY')
    assert preserved_expiry['proposed']['final']['decision'] == 'ALLOW'
    with pytest.raises(ValueError): compare_membership_policies(7, 2, '')
    with pytest.raises(ValueError): compare_membership_policies(True, 2)
    with pytest.raises(ValueError): compare_membership_policies(31, 2)


def test_invalid_sequences_and_unsupported_operation_rejected():
    policy = MembershipPolicy(version='old', grace_days=7)
    model = MembershipReference(policy, policy, 'ACTIVE_POLICY')
    with pytest.raises(ValueError): model.apply(MembershipOperation(kind='CHECK', day=1))
    model.apply(MembershipOperation(kind='CREATE', day=0, plan='PLUS', term_days=10))
    with pytest.raises(ValueError): model.apply(MembershipOperation(kind='CREATE', day=0, plan='PLUS', term_days=10))
    model.apply(MembershipOperation(kind='ACTIVATE', day=1))
    with pytest.raises(ValueError): model.apply(MembershipOperation(kind='ACTIVATE', day=2))
    with pytest.raises(ValueError): model.apply(MembershipOperation(kind='CHECK', day=0))
    with pytest.raises(ValidationError): MembershipOperation(kind='CHARGE', day=1)
    with pytest.raises(ValidationError): MembershipOperation(kind='RENEW', day=1, term_days=0)


def test_repeated_expiry_has_truthful_reason_and_renewal_restores_access():
    old = MembershipPolicy(version='old', grace_days=7)
    new = MembershipPolicy(version='new', grace_days=2)
    model = MembershipReference(old, new, 'ACTIVE_POLICY')
    model.apply(MembershipOperation(kind='CREATE', day=0, plan='PLUS', term_days=10))
    model.apply(MembershipOperation(kind='ACTIVATE', day=11))
    assert model.apply(MembershipOperation(kind='EXPIRE', day=12))['status'] == 'ACTIVE'
    assert model.apply(MembershipOperation(kind='EXPIRE', day=14))['status'] == 'EXPIRED'
    repeat = model.apply(MembershipOperation(kind='EXPIRE', day=15))
    assert (repeat['decision'], repeat['reason'], repeat['status']) == ('NO_CHANGE', 'ALREADY_EXPIRED', 'EXPIRED')
    assert model.apply(MembershipOperation(kind='CHECK', day=15))['decision'] == 'DENY'
    renewed = model.apply(MembershipOperation(kind='RENEW', day=16, term_days=30))
    assert (renewed['status'], renewed['paid_through_day']) == ('ACTIVE', 46)
    assert model.apply(MembershipOperation(kind='CHECK', day=17))['decision'] == 'ALLOW'


def test_subscription_research_api_is_authenticated_read_only(tmp_path):
    async def scenario():
        app = create_app(str(tmp_path / 'v6.db'), bootstrap_token='v6-local-token-0000000000000000000000', serve_frontend=False)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://testserver', timeout=10) as client:
            path = '/api/platform/research-cases/subscription'
            assert (await client.get(path)).status_code == 401
            login = await client.post('/api/auth/login', json={'token':'v6-local-token-0000000000000000000000'})
            assert login.status_code == 200
            client.headers['x-csrf-token'] = login.json()['csrf_token']
            response = await client.get(path, params={'previous_grace_days':7,'proposed_grace_days':2,'existing_rule':'ACTIVE_POLICY'})
            assert response.status_code == 200
            assert response.json()['scope'] == 'EXPERIMENTAL_SUBSCRIPTION_REFERENCE_V1'
            assert response.json()['release_authority'] is False
            assert (await client.get(path)).status_code == 422
            assert (await client.get(path, params={'previous_grace_days':31})).status_code == 422
            assert (await client.get(path, params={'existing_rule':'UNKNOWN'})).status_code == 422
            assert (await client.post(path, json={'release_authority':True})).status_code == 405
            catalog = (await client.get('/api/platform/capabilities')).json()
            assert {x['id'] for x in catalog['authoritative']} == {'BASE_TRANSITION_V1','ENHANCED_INTERACTION_V2'}
            assert any(x['id']=='subscription_reference' and not x['release_authority'] for x in catalog['experimental'])
        app.state.engine.shutdown()
    asyncio.run(scenario())
