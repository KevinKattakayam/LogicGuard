"""End-to-end orchestration assertions through the real FastAPI route layer."""
import asyncio
import json
import time
from threading import Event

import httpx

from backend.app.orchestration.api import create_app


PAYLOAD = {
    'title': 'Lower refund limit',
    'requirement': 'Reduce the refund approval limit from ₹10,000 to ₹5,000.',
    'old_limit_minor': 1_000_000,
    'new_limit_minor': 500_000,
    'old_cap_minor': 2_000_000,
    'new_cap_minor': 2_000_000,
}


TOKEN = 'logicguard-test-bootstrap-token-0000000000000000'

async def _client(app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://testserver', timeout=20) as bootstrap:
        response=await bootstrap.post('/api/auth/login',json={'token':TOKEN})
        assert response.status_code==200,response.text
        session_cookie=bootstrap.cookies.get('lg_session')
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://testserver',
                            timeout=20,cookies={'lg_session':session_cookie},
                            headers={'x-csrf-token':response.json()['csrf_token']})


async def _complete(client, ident, candidate='correct'):
    response = await client.post('/api/runs', json={
        'change_id': ident, 'revision': 1, 'candidate': candidate,
        'demo': candidate != 'correct', 'trace_budget': 100,
        'operation_budget': 1000,
    })
    assert response.status_code == 202, response.text
    run_id = response.json()['id']
    for _ in range(300):
        run = (await client.get(f'/api/runs/{run_id}')).json()
        if run['state'] in ('COMPLETED', 'FAILED'):
            return run
        await asyncio.sleep(.05)
    raise AssertionError('bounded run did not finish')


async def _approve(client, ident):
    analysis = await client.post(f'/api/changes/{ident}/analysis', json={'mode': 'offline'})
    assert analysis.status_code == 200, analysis.text
    experiments = await client.post(f'/api/changes/{ident}/experiments')
    assert experiments.status_code == 200, experiments.text
    assert experiments.json()['experiments']['experiments']
    hypotheses = experiments.json()['analysis']['hypotheses']
    selected = {h['field']: h['hypothesis_id'] for h in hypotheses if h['value'] in ('ACTIVE_POLICY', 'PRESERVE_APPROVAL')}
    assert selected
    response = await client.post(f'/api/changes/{ident}/selection', json={'selected': selected})
    assert response.status_code == 200, response.text
    response = await client.post(f'/api/changes/{ident}/approval', json={
        'event_id': 'test-review-event',
    })
    assert response.status_code == 200, response.text
    assert response.json()['state'] == 'APPROVED'


def test_actual_pass_block_hold_and_persistence(tmp_path):
    async def scenario():
        path = str(tmp_path / 'workspace.db')
        app = create_app(path, demo_mode=True, serve_frontend=False,bootstrap_token=TOKEN)
        async with await _client(app) as client:
            response = await client.post('/api/changes', json=PAYLOAD)
            assert response.status_code == 201, response.text
            ident = response.json()['id']
            hold = await _complete(client, ident)
            assert hold['decision'] == 'HOLD'
            await _approve(client, ident)
            correct = await _complete(client, ident)
            assert correct['decision'] == 'PASS', correct
            fault = await _complete(client, ident, 'stale_pending')
            assert fault['decision'] == 'BLOCK', fault
            assert fault['report']['blocking']
            details = (await client.get(f"/api/runs/{fault['id']}/details")).json()
            assert details['findings'] and details['reductions'] and details['diagnoses']
            replay = await client.post(f"/api/runs/{fault['id']}/replay")
            assert replay.status_code == 200
            assert replay.json()['status'] == 'CONFIRMED'
            evidence = await client.get(f"/api/runs/{fault['id']}/evidence")
            assert evidence.status_code == 200
            imported = await client.post('/api/evidence/import', content=evidence.content,
                                         headers={'content-type': 'application/json'})
            assert imported.status_code == 201, imported.text
            assert imported.json()['trusted_for_release'] is False
            revised = await client.post(f'/api/changes/{ident}/revisions', json={
                **PAYLOAD, 'requirement': PAYLOAD['requirement'] + ' Clarify pending refunds.',
                'expected_revision': 1,
            })
            assert revised.status_code == 201
            assert revised.json()['revision'] == 2 and revised.json()['state'] == 'DRAFT'
            stale = await client.post('/api/runs', json={'change_id': ident, 'revision': 1})
            assert stale.status_code == 409
            history = await client.get(f'/api/changes/{ident}/revisions/1')
            assert history.json()['state'] == 'APPROVED'
            run_id = fault['id']
        app.state.engine.shutdown()
        reopened = create_app(path, demo_mode=True, serve_frontend=False,bootstrap_token=TOKEN)
        async with await _client(reopened) as client:
            assert (await client.get(f'/api/runs/{run_id}')).json()['decision'] == 'BLOCK'
            assert len((await client.get('/api/runs')).json()) == 3
            assert (await client.get(f'/api/changes/{ident}')).json()['revision'] == 2
        reopened.state.engine.shutdown()
    asyncio.run(scenario())


def test_input_security_and_untrusted_import(tmp_path):
    async def scenario():
        app = create_app(str(tmp_path / 'security.db'), demo_mode=False, serve_frontend=False,bootstrap_token=TOKEN)
        async with await _client(app) as client:
            assert (await client.post('/api/changes', json={**PAYLOAD, 'decision': 'PASS'})).status_code == 422
            assert (await client.post('/api/changes', json={**PAYLOAD, 'old_limit_minor': -1})).status_code == 422
            assert (await client.post('/api/changes', json=PAYLOAD, headers={'origin': 'https://evil.example'})).status_code == 403
            assert (await client.post('/api/changes', json=PAYLOAD, headers={'content-length': '4000001'})).status_code == 413
            ident = (await client.post('/api/changes', json=PAYLOAD)).json()['id']
            assert (await client.post(f'/api/changes/{ident}/analysis', json={'mode': 'live'})).status_code == 403
            assert (await client.post('/api/runs', json={'change_id': ident, 'revision': 1,
                'candidate': 'stale_pending', 'demo': True})).status_code == 403
            assert (await client.post('/api/runs', json={'change_id': ident, 'revision': 1,
                'candidate': 'arbitrary-executable'})).status_code == 403
            assert (await client.post('/api/evidence/import', content=b'{}')).status_code >= 400
            assert (await client.get('/api/changes/not-a-change')).status_code == 404
        app.state.engine.shutdown()
    asyncio.run(scenario())


def test_bounded_concurrency_and_restart_marker(tmp_path):
    async def scenario():
        path = str(tmp_path / 'concurrent.db')
        app = create_app(path, demo_mode=True, serve_frontend=False, max_concurrent=1,bootstrap_token=TOKEN)
        release = Event()
        entered = Event()
        original = app.state.engine._run

        def held(*args):
            entered.set()
            assert release.wait(5)
            original(*args)

        app.state.engine._run = held
        async with await _client(app) as client:
            ident = (await client.post('/api/changes', json=PAYLOAD)).json()['id']
            first = await client.post('/api/runs', json={'change_id': ident, 'revision': 1})
            assert first.status_code == 202
            assert entered.wait(2)
            second = await client.post('/api/runs', json={'change_id': ident, 'revision': 1})
            assert second.status_code == 429
            assert second.json()['code'] == 'BUSY'
            release.set()
            for _ in range(100):
                run = (await client.get(f"/api/runs/{first.json()['id']}")).json()
                if run['state'] == 'COMPLETED':
                    break
                await asyncio.sleep(.02)
            assert run['decision'] == 'HOLD'
        app.state.engine.shutdown()
        from backend.app.orchestration.store import Store
        store = Store(path)
        run_id = store.create_run(ident, 1, 'correct')
        store.update_run(run_id, state='RUNNING', stage='EXECUTING_OBLIGATIONS')
        restarted = Store(path)
        row = restarted.get_run(run_id)
        assert row['state'] == 'FAILED' and row['error_code'] == 'SERVER_RESTART'
    asyncio.run(scenario())


def test_additional_controlled_fault_scenarios(tmp_path):
    async def scenario():
        app = create_app(str(tmp_path / 'faults.db'), demo_mode=True, serve_frontend=False,bootstrap_token=TOKEN)
        async with await _client(app) as client:
            cases = [
                ('retry_reset', PAYLOAD),
                ('stale_cap', {**PAYLOAD, 'title': 'Lower account payout cap',
                               'requirement': 'Reduce the account payout cap from ₹20,000 to ₹12,000. New payouts follow the active cap.',
                               'new_limit_minor': 1_000_000, 'new_cap_minor': 1_200_000}),
            ]
            for candidate, payload in cases:
                ident = (await client.post('/api/changes', json=payload)).json()['id']
                await _approve(client, ident)
                run = await _complete(client, ident, candidate)
                assert run['decision'] == 'BLOCK', (candidate, run)
                assert run['report']['blocking']
        app.state.engine.shutdown()
    asyncio.run(scenario())
