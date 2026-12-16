"""Finite-catalogue clarification planning; never a release-gate test shortcut."""
import json
from pathlib import Path

import pytest
import asyncio
import httpx

from backend.app.intent.mcap import analyze_catalogue, refund_catalogue, subscription_catalogue
from backend.app.orchestration.api import create_app


def world(name, outcome):
    return {'id': name, 'outcomes': {'case': outcome}}


def question(name, answers):
    return {'id': name, 'answers': answers}


def test_exact_minimum_and_baselines_do_not_promote_research():
    worlds = [world('a', 'ALLOW'), world('b', 'DENY'), world('c', 'HOLD')]
    questions = [question('irrelevant', {'a': 'same', 'b': 'same', 'c': 'same'}),
                 question('left', {'a': 'A', 'b': 'B', 'c': 'B'}),
                 question('right', {'a': 'A', 'b': 'A', 'c': 'C'})]
    result = analyze_catalogue(worlds, ['case'], questions)
    plan = result['planning']
    assert plan['status'] == 'OPTIMAL_WITHIN_CATALOGUE'
    assert plan['minimum_question_ids'] == ['left', 'right']
    assert plan['baselines']['original_order'] == ['irrelevant', 'left', 'right']
    assert plan['relevant_pair_count'] == 3
    assert result['release_authority'] is False and result['candidate_executed'] is False


def test_ties_stable_and_one_question():
    worlds = [world('a', 'ALLOW'), world('b', 'DENY')]
    tied = analyze_catalogue(worlds, ['case'], [question('q2', {'a': 'a', 'b': 'b'}),
                                                   question('q1', {'a': 'a', 'b': 'b'})])
    assert tied['planning']['minimum_question_ids'] == ['q1']
    assert tied['planning']['tied_minimum_set_count'] == 2
    stable = analyze_catalogue([world('a', 'ALLOW'), world('b', 'ALLOW')], ['case'], [])
    assert stable['cases'][0]['classification'] == 'STABLE'
    assert stable['planning']['minimum_question_ids'] == []
    assert stable['planning']['relevant_pair_count'] == 0
    assert analyze_catalogue(worlds, ['case'], [question('q', {'a': 'a', 'b': 'b'})])['planning']['minimum_question_ids'] == ['q']


def test_missing_unsupported_unanswerable_and_budget_are_explicit():
    q = question('q', {'a': 'same', 'b': 'same'})
    incomplete = analyze_catalogue([world('a', 'ALLOW'), world('b', None)], ['case'], [q])
    assert incomplete['cases'][0]['classification'] == 'INSUFFICIENT_INFORMATION'
    assert incomplete['outcome_groups'] == []
    assert incomplete['planning']['status'] == 'INCOMPLETE_OBSERVATIONS'
    unsupported = analyze_catalogue([world('a', 'ALLOW'), world('b', 'UNSUPPORTED')], ['case'], [q])
    assert unsupported['cases'][0]['classification'] == 'UNSUPPORTED'
    assert unsupported['planning']['status'] == 'INCOMPLETE_OBSERVATIONS'
    unresolved = analyze_catalogue([world('a', 'ALLOW'), world('b', 'DENY')], ['case'], [q])
    assert unresolved['planning']['status'] == 'UNRESOLVED_DISTINCTION'
    assert unresolved['planning']['unresolved_pairs'] == [('a', 'b')]
    exhausted = analyze_catalogue([world('a', 'ALLOW'), world('b', 'DENY')], ['case'],
                                  [question('q', {'a': 'a', 'b': 'b'})], max_subsets=1)
    assert exhausted['planning']['status'] == 'BUDGET_EXHAUSTED'
    assert exhausted['planning']['minimum_question_ids'] is None


def test_catalogue_rejects_missing_answers_and_duplicate_identities():
    with pytest.raises(ValueError):
        analyze_catalogue([world('a', 'ALLOW'), world('b', 'DENY')], ['case'],
                          [question('q', {'a': 'A'})])
    with pytest.raises(ValueError):
        analyze_catalogue([world('a', 'ALLOW'), world('a', 'DENY')], ['case'], [])


def test_supported_reference_catalogues_are_bounded_and_unapproved():
    contract = json.loads((Path(__file__).parents[1] / 'examples' / 'approved_contract.json').read_text())
    contract['approval'] = {'status': 'DRAFT'}
    change = {'id': 'synthetic', 'revision': 1, 'state': 'DRAFT',
              'request': {'draft_contract': contract, 'sources': []}}
    refund = refund_catalogue(change)
    subscription = subscription_catalogue()
    assert refund['planning']['minimum_question_ids'] == ['approved', 'pending']
    assert len(refund['interpretations']) == 4
    assert all(row['classification'] == 'INTERPRETATION_DEPENDENT' for row in refund['cases'])
    assert subscription['planning']['minimum_question_ids'] == ['existing']
    assert subscription['release_authority'] is False and subscription['signed_evidence'] is False
    assert subscription['interpretation_status'] == 'PROPOSED_NOT_APPROVED'
    assert subscription_catalogue(7, 7)['planning']['minimum_question_ids'] == []
    revised = json.loads(json.dumps(change))
    revised['revision'] = 2
    assert refund_catalogue(revised)['catalogue_identity'] != refund['catalogue_identity']
    changed_policy = json.loads(json.dumps(change))
    changed_policy['request']['draft_contract']['new_policy']['aggregate_cap_minor'] += 1
    assert refund_catalogue(changed_policy)['catalogue_identity'] != refund['catalogue_identity']
    assert subscription_catalogue(7, 3)['catalogue_identity'] != subscription['catalogue_identity']
    increased = subscription_catalogue(2, 7)
    assert increased['cases'][0]['classification'] == 'INTERPRETATION_DEPENDENT'
    assert increased['planning']['minimum_question_ids'] == ['existing']


def test_mcap_api_is_authenticated_read_only_and_bound_to_stored_revision(tmp_path):
    async def scenario():
        app = create_app(str(tmp_path / 'mcap.db'), bootstrap_token='mcap-local-token-00000000000000000000', serve_frontend=False)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://testserver', timeout=10) as client:
            subscription_path = '/api/platform/research-cases/mcap-subscription'
            assert (await client.get(subscription_path)).status_code == 401
            login = await client.post('/api/auth/login', json={'token':'mcap-local-token-00000000000000000000'})
            assert login.status_code == 200
            client.headers['x-csrf-token'] = login.json()['csrf_token']
            created = await client.post('/api/changes', json={'title':'MCAP synthetic limit review',
                'requirement':'Reduce the refund approval limit from 10000 to 4300.',
                'old_limit_minor':1000000,'new_limit_minor':430000,
                'old_cap_minor':2000000,'new_cap_minor':2000000})
            assert created.status_code == 201
            path = f"/api/changes/{created.json()['id']}/mcap"
            assert (await client.get(path)).status_code == 422
            result = await client.get(path, params={'revision':1})
            assert result.status_code == 200
            body = result.json()
            assert body['release_authority'] is False and body['candidate_executed'] is False
            assert body['revision'] == 1 and body['planning']['minimum_question_ids'] == ['approved','pending']
            assert (await client.get(path, params={'revision':2})).status_code == 404
            assert (await client.post(path, json={'release_authority':True})).status_code == 405
            subscription = await client.get(subscription_path)
            assert subscription.status_code == 200 and subscription.json()['signed_evidence'] is False
            assert (await client.get(subscription_path, params={'previous_grace_days':31})).status_code == 422
            assert (await client.post(subscription_path, json={'approved':True})).status_code == 405
        app.state.engine.shutdown()
    asyncio.run(scenario())
