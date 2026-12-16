"""Advisory V8 records never acquire approval or release authority."""
import asyncio
import hashlib
import json
from pathlib import Path
import httpx
import pytest

from backend.app.intent.counterfactual import compare_interpretations
from backend.app.intent.mcap import refund_catalogue, subscription_catalogue
from backend.app.orchestration.api import create_app
from backend.app.orchestration.store import Store
from backend.app.orchestration.dossier import build_dossier
from tests.test_v3_review import change, run
from backend.app.orchestration.review import policy_impact, run_review, traceability_graph
from benchmarks.v8_mcap_study import run_study


def test_counterfactual_uses_same_reference_cases_and_one_assumption():
    catalogue = subscription_catalogue(7, 2)
    result = compare_interpretations(catalogue, 'subscription:ACTIVE_POLICY',
                                     'subscription:CREATION_POLICY')
    assert result['release_authority'] is False and result['candidate_executed'] is False
    assert result['changed_assumption'] == 'existing'
    assert result['cases'][0]['classification'] == 'INTERPRETATION_DEPENDENT'
    assert result['cases'][0]['reference_operations'] == catalogue['reference_case_inputs'][result['cases'][0]['case_id']]
    with pytest.raises(ValueError, match='different'):
        compare_interpretations(catalogue, 'subscription:ACTIVE_POLICY', 'subscription:ACTIVE_POLICY')
    with pytest.raises(ValueError, match='unsupported'):
        compare_interpretations(catalogue, 'invented', 'subscription:ACTIVE_POLICY')


def test_counterfactual_missing_observation_is_not_agreement():
    catalogue = subscription_catalogue()
    catalogue['cases'][0]['outcomes']['subscription:ACTIVE_POLICY'] = None
    result = compare_interpretations(catalogue, 'subscription:ACTIVE_POLICY', 'subscription:CREATION_POLICY')
    assert result['cases'][0]['classification'] == 'INSUFFICIENT_INFORMATION'


def test_store_rejects_stale_review_atomically(tmp_path):
    store = Store(str(tmp_path / 'v8.db'))
    ident = store.create_change('change', '{}')
    store.create_change('changed', '{}', ident, 2)
    with pytest.raises(ValueError, match='stale'):
        store.add_semantic_review(ident, 1, 'h', 'i', 'q', 'a', 'AGREE', 'reason', None, 'operator')
    assert store.list_semantic_reviews(ident, 1) == []


def test_dossier_copies_gate_and_marks_historical_revision_without_reuse():
    historical = change()
    current = {**historical, 'revision': 3}
    record = run({'decision': 'HOLD', 'reason_codes': ['REQUIRED_EVIDENCE_INCOMPLETE'],
                  'contract_hash': 'contract-hash', 'satisfied': [], 'unresolved': [], 'inapplicable': []})
    review = run_review(historical, record)
    graph = traceability_graph(historical, record, review, None)
    catalogue = {'change_id': 'change-1', 'revision': 2, 'catalogue_identity': 'catalogue',
                 'interpretations': [], 'questions': [], 'cases': [], 'outcome_groups': [], 'planning': {}}
    feedback = [{'id': 'feedback-1', 'change_id': 'change-1', 'revision': 2,
                 'catalogue_hash': 'catalogue', 'stance': 'UNCERTAIN'}]
    applicability = [{'run_id': 'run-1', 'state': 'BOUND_TO_PREVIOUS_REVISION'}]
    dossier = build_dossier(current, historical, record, review, graph, catalogue,
                            feedback, applicability, policy_impact(historical))
    assert dossier['signed'] is False and dossier['release_authority'] is False
    assert dossier['gate_decision'] == 'HOLD'
    assert dossier['run_is_current_revision'] is False
    assert dossier['evidence_applicability']['state'] == 'BOUND_TO_PREVIOUS_REVISION'
    assert dossier['unresolved_human_feedback'] == ['feedback-1']
    assert dossier['clarification_to_contract_binding'] == 'NOT_ESTABLISHED'
    with pytest.raises(ValueError, match='catalogue binding'):
        build_dossier(current, historical, record, review, graph,
                      {**catalogue, 'revision': 3}, feedback, applicability, policy_impact(historical))


def test_advisory_review_auth_csrf_revision_and_catalogue_binding(tmp_path):
    async def scenario():
        token = 'v8-local-bootstrap-token-at-least-32-characters'
        app = create_app(str(tmp_path / 'api.db'), bootstrap_token=token, serve_frontend=False)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='http://testserver') as client:
            body = {'title': 'Review approval threshold', 'requirement': 'Lower refund approval limit.',
                    'old_limit_minor': 1000000, 'new_limit_minor': 430000,
                    'old_cap_minor': 2000000, 'new_cap_minor': 2000000}
            assert (await client.post('/api/changes', json=body)).status_code == 401
            login = await client.post('/api/auth/login', json={'token': token})
            csrf = {'X-CSRF-Token': login.json()['csrf_token']}
            created = (await client.post('/api/changes', json=body, headers=csrf)).json()
            ident = created['id']
            catalogue = (await client.get(f'/api/changes/{ident}/mcap', params={'revision': 1})).json()
            world = catalogue['interpretations'][0]['id']
            question = catalogue['questions'][0]
            payload = {'revision': 1, 'catalogue_identity': catalogue['catalogue_identity'],
                       'interpretation_id': world, 'question_id': question['id'],
                       'answer': question['answers'][world], 'stance': 'UNCERTAIN',
                       'rationale': 'Needs business-owner clarification.'}
            path = f'/api/changes/{ident}/semantic-reviews'
            assert (await client.post(path, json=payload)).status_code == 403
            assert (await client.post(path, json={**payload, 'answer': 'forged'}, headers=csrf)).status_code == 409
            recorded = await client.post(path, json=payload, headers=csrf)
            assert recorded.status_code == 201, recorded.text
            assert recorded.json()['principal'] == login.json()['principal_id']
            assert recorded.json()['stance'] == 'UNCERTAIN'
            assert 'release_authority' not in recorded.json()
            assert (await client.get(f'/api/changes/{ident}/counterfactual', params={
                'revision': 1, 'original': catalogue['interpretations'][0]['id'],
                'alternative': catalogue['interpretations'][1]['id']})).status_code == 200
            subscription = await client.get('/api/platform/research-cases/mcap-subscription/counterfactual',
                params={'original': 'subscription:ACTIVE_POLICY',
                        'alternative': 'subscription:CREATION_POLICY'})
            assert subscription.status_code == 200
            assert subscription.json()['release_authority'] is False
            assert subscription.json()['changed_assumption'] == 'existing'
            revised = await client.post(f'/api/changes/{ident}/revisions', json={
                **body, 'expected_revision': 1, 'new_limit_minor': 420000}, headers=csrf)
            assert revised.status_code == 201, revised.text
            assert (await client.post(path, json=payload, headers=csrf)).status_code == 409
            history = (await client.get(path, params={'revision': 1})).json()
            assert history['records'][0]['catalogue_binding'] == 'MATCHES_RETAINED_CATALOGUE'
            assert history['current_revision'] == 2
            await client.post('/api/auth/logout', headers=csrf)
            assert (await client.post(path, json=payload, headers=csrf)).status_code == 401
        app.state.engine.shutdown()
    asyncio.run(scenario())


def test_frozen_abstract_study_preserves_negative_and_incomplete_cases():
    root = Path(__file__).resolve().parents[1] / 'benchmarks'
    digest = (root / 'v8_mcap_protocol.sha256').read_text().split()[0]
    assert hashlib.sha256((root / 'v8_mcap_protocol.json').read_bytes()).hexdigest() == digest
    retained = json.loads((root / 'v8_mcap_result.json').read_text())
    reproduced = run_study()
    for row in reproduced['rows']:
        old = next(item for item in retained['rows'] if item['case_id'] == row['case_id'])
        for key in ('status', 'exact_selected', 'baseline_selected', 'subsets_examined',
                    'unresolved_pair_count', 'tied_minimum_set_count'):
            assert row[key] == old[key]
    assert retained['case_count'] == 8
    assert {row['status'] for row in retained['rows']} == {
        'OPTIMAL_WITHIN_CATALOGUE', 'INCOMPLETE_OBSERVATIONS',
        'UNRESOLVED_DISTINCTION', 'BUDGET_EXHAUSTED'}
