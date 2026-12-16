"""V9 association is explicit, revision-bound and advisory."""
import asyncio

import httpx

from backend.app.orchestration.api import create_app
from backend.app.orchestration.store import Store
from tests.integration.test_phase6_security import PAYLOAD, TOKEN


def test_store_link_is_atomic_current_and_duplicate_safe(tmp_path):
    store = Store(str(tmp_path / 'link.db'))
    ident = store.create_change('sample', '{}')
    feedback = store.add_semantic_review(ident, 1, 'catalogue', 'world', 'pending',
                                         'ACTIVE_POLICY', 'AGREE', 'reason', None, 'local-operator')
    store.update_change(ident, 1, approval_json='{"contract_hash":"contract","approval_event_id":"event"}',
                        state='APPROVED')
    link = store.add_intent_contract_link(ident, 1, feedback, 'catalogue', 'contract',
                                         'event', 'CONFIRM', 'local-operator')
    assert store.list_intent_contract_links(ident, 1)[0]['id'] == link
    try:
        store.add_intent_contract_link(ident, 1, feedback, 'catalogue', 'contract',
                                       'event', 'CONFIRM', 'local-operator')
    except ValueError as exc:
        assert 'already recorded' in str(exc)
    else:
        raise AssertionError('duplicate association accepted')
    store.create_change('next', '{}', ident, 2)
    try:
        store.add_intent_contract_link(ident, 1, feedback, 'catalogue', 'contract',
                                       'event', 'CONFIRM', 'local-operator')
    except ValueError as exc:
        assert 'current approved' in str(exc)
    else:
        raise AssertionError('stale association accepted')


def test_api_requires_explicit_matching_clause_and_preserves_gate(tmp_path):
    async def scenario():
        app = create_app(str(tmp_path / 'api.db'), bootstrap_token=TOKEN, serve_frontend=False)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='http://testserver') as client:
            login = await client.post('/api/auth/login', json={'token': TOKEN})
            assert login.status_code == 200
            csrf = {'x-csrf-token': login.json()['csrf_token']}
            created = await client.post('/api/changes', json=PAYLOAD, headers=csrf)
            ident = created.json()['id']
            catalogue = (await client.get(f'/api/changes/{ident}/mcap', params={'revision': 1})).json()
            interpretation = next(row for row in catalogue['interpretations']
                                  if row['assumptions']['pending'] == 'ACTIVE_POLICY'
                                  and row['assumptions']['approved'] == 'PRESERVE_APPROVAL')
            question = next(row for row in catalogue['questions'] if row['id'] == 'pending')
            feedback_body = {'revision': 1, 'catalogue_identity': catalogue['catalogue_identity'],
                             'interpretation_id': interpretation['id'], 'question_id': 'pending',
                             'answer': question['answers'][interpretation['id']], 'stance': 'AGREE',
                             'rationale': 'This is the intended pending rule.'}
            feedback = await client.post(f'/api/changes/{ident}/semantic-reviews',
                                         json=feedback_body, headers=csrf)
            assert feedback.status_code == 201, feedback.text
            analysis = (await client.post(f'/api/changes/{ident}/analysis',
                                          json={'mode': 'offline'}, headers=csrf)).json()
            assert (await client.post(f'/api/changes/{ident}/experiments', headers=csrf)).status_code == 200
            selected = {h['field']: h['hypothesis_id'] for h in analysis['analysis']['hypotheses']
                        if h['value'] in ('ACTIVE_POLICY', 'PRESERVE_APPROVAL')}
            assert (await client.post(f'/api/changes/{ident}/selection',
                                      json={'selected': selected}, headers=csrf)).status_code == 200
            approved = await client.post(f'/api/changes/{ident}/approval',
                                         json={'event_id': 'v9-review'}, headers=csrf)
            assert approved.status_code == 200, approved.text
            approval = approved.json()['approval']
            body = {'revision': 1, 'feedback_id': feedback.json()['id'],
                    'catalogue_identity': catalogue['catalogue_identity'],
                    'contract_hash': approval['contract_hash'],
                    'approval_event_id': approval['approval_event_id'], 'relation': 'CONFIRM'}
            route = f'/api/changes/{ident}/intent-contract-links'
            assert (await client.post(route, json=body)).status_code == 403
            assert (await client.post(route, json={**body, 'contract_hash': 'wrong'},
                                      headers=csrf)).status_code == 409
            linked = await client.post(route, json=body, headers=csrf)
            assert linked.status_code == 201, linked.text
            assert linked.json()['principal'] == login.json()['principal_id']
            assert (await client.post(route, json=body, headers=csrf)).status_code == 409
            history = (await client.get(route, params={'revision': 1})).json()
            assert history['release_authority'] is False and len(history['records']) == 1
            assert (await client.post(f'/api/changes/{ident}/revisions', json={
                **PAYLOAD, 'expected_revision': 1, 'new_limit_minor': 420000}, headers=csrf)).status_code == 201
            assert (await client.post(route, json=body, headers=csrf)).status_code == 409
            assert (await client.get(route, params={'revision': 1})).json()['current_revision'] == 2
            await client.post('/api/auth/logout', headers=csrf)
            assert (await client.post(route, json=body, headers=csrf)).status_code == 401
        app.state.engine.shutdown()
    asyncio.run(scenario())
