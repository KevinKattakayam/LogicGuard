"""Release scope and compound evidence regressions."""
from dataclasses import replace

from benchmarks.run import fixture
from backend.app.planner.interactions import synthesize_interactions
from backend.app.verification.engine import execute
from backend.app.verification.interactions import compound_evidence_valid
from backend.app.assurance.scopes import BASE, ENHANCED, decide_scoped


def test_compound_coverage_requires_the_final_operation_and_state():
    contract = fixture('phase8a-false-compound', 1000000, 500000, 2500000, 1200000)
    obligation = next(x for x in synthesize_interactions(contract) if x.id.endswith('approval_cap'))
    plan = obligation.plan
    result = execute(contract, plan)
    assert compound_evidence_valid(contract, obligation, result)
    assert not compound_evidence_valid(contract, obligation, replace(result, expected=result.expected[:-1]))
    assert not compound_evidence_valid(contract, obligation, replace(result, actual=result.actual[:-1]))
    bogus = replace(result, expected=tuple(o.model_copy(update={'ledger': ()}) for o in result.expected))
    assert not compound_evidence_valid(contract, obligation, bogus)


def test_scoped_gate_correct_fault_and_missing_interaction():
    contract = fixture('phase8a-scope', 1000000, 500000, 2500000, 1200000)
    assert decide_scoped(contract, 'correct', scope_id=BASE)[0].decision == 'PASS'
    assert decide_scoped(contract, 'correct', scope_id=ENHANCED)[0].decision == 'PASS'
    assert decide_scoped(contract, 'stale_pending', scope_id=ENHANCED)[0].decision == 'BLOCK'
    base_only = decide_scoped(contract, 'approval_bypasses_cap', scope_id=BASE)[0]
    assert base_only.decision == 'PASS'
    assert decide_scoped(contract, 'approval_bypasses_cap', scope_id=ENHANCED)[0].decision == 'BLOCK'
    assert decide_scoped(contract, 'correct', scope_id=ENHANCED,
                         interaction_trace_budget=0)[0].decision == 'HOLD'


def test_signed_enhanced_evidence_and_scope_rejection(tmp_path):
    import asyncio
    import httpx
    from backend.app.orchestration.api import create_app
    from backend.app.security.attestation import generate_keypair, load_public, load_private, verify_envelope, DOMAIN
    from backend.app.security.manifest import digest, canonical
    import base64, json
    private, public = tmp_path/'private.pem', tmp_path/'public.pem'
    generate_keypair(private, public)
    async def scenario():
        app = create_app(str(tmp_path/'scope.db'), serve_frontend=False, demo_mode=True,
                         bootstrap_token='phase8a-bootstrap-000000000000000000',
                         signing_key_path=private, trusted_key_path=public)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='http://testserver', timeout=30) as client:
            login = await client.post('/api/auth/login', json={'token':'phase8a-bootstrap-000000000000000000'})
            client.headers['x-csrf-token'] = login.json()['csrf_token']
            payload = {'title':'Enhanced contract','requirement':'Reduce the refund approval limit from ₹10,000 to ₹5,000. New payouts use the active cap.',
                       'old_limit_minor':1000000,'new_limit_minor':500000,
                       'old_cap_minor':2500000,'new_cap_minor':1200000}
            change = (await client.post('/api/changes',json=payload)).json()
            ident = change['id']
            analysis = (await client.post(f'/api/changes/{ident}/analysis',json={'mode':'offline'})).json()
            await client.post(f'/api/changes/{ident}/experiments')
            selected = {h['field']:h['hypothesis_id'] for h in analysis['analysis']['hypotheses']
                        if h['value'] in ('ACTIVE_POLICY','PRESERVE_APPROVAL')}
            assert (await client.post(f'/api/changes/{ident}/selection',json={'selected':selected})).status_code == 200
            assert (await client.post(f'/api/changes/{ident}/approval',json={'event_id':'phase8a-review'})).status_code == 200
            started = await client.post('/api/runs',json={'change_id':ident,'revision':1,
                'scope_id':ENHANCED})
            assert started.status_code == 202, started.text
            run_id = started.json()['id']
            for _ in range(400):
                run = (await client.get(f'/api/runs/{run_id}')).json()
                if run['state'] in ('COMPLETED','FAILED','CANCELLED'):
                    break
                await asyncio.sleep(.04)
            assert run['state'] == 'COMPLETED', run
            assert run['decision'] == 'PASS', run
            envelope = (await client.get(f'/api/runs/{run_id}/attestation')).json()
            verified = verify_envelope(envelope,load_public(public),
                expected_contract=run['report']['contract_hash'],
                expected_candidate=run['manifest']['content_hash'], expected_scope=ENHANCED)
            assert verified['trusted_release_eligible']
            assert not verify_envelope(envelope,load_public(public),
                expected_contract=run['report']['contract_hash'],
                expected_candidate=run['manifest']['content_hash'], expected_scope=BASE)['trusted_release_eligible']
            legacy_start = await client.post('/api/runs',json={'change_id':ident,'revision':1,
                'scope_id':BASE})
            for _ in range(400):
                legacy = (await client.get(f"/api/runs/{legacy_start.json()['id']}")).json()
                if legacy['state'] in ('COMPLETED','FAILED','CANCELLED'):
                    break
                await asyncio.sleep(.04)
            assert legacy['decision'] == 'PASS'
            legacy_envelope = (await client.get(f"/api/runs/{legacy['id']}/attestation")).json()
            assert not verify_envelope(legacy_envelope,load_public(public),
                expected_contract=legacy['report']['contract_hash'],
                expected_candidate=legacy['manifest']['content_hash'],
                expected_scope=ENHANCED)['trusted_release_eligible']
            def resign(changed):
                changed['bundle']['content_hash'] = digest({k:v for k,v in changed['bundle'].items() if k!='content_hash'})
                changed['bundle_digest'] = digest(changed['bundle'])
                signed = {k:v for k,v in changed.items() if k not in ('signature','content_digest')}
                changed['content_digest'] = digest(signed)
                changed['signature'] = base64.b64encode(load_private(private).sign(DOMAIN+canonical(signed))).decode()
                return changed
            altered = json.loads(json.dumps(envelope))
            altered['bundle']['interaction']['entries'][0]['result']['expected'][-1]['reason'] = 'PAID'
            altered['bundle']['scoped_gate']['interaction'] = altered['bundle']['interaction']
            with __import__('pytest').raises(ValueError):
                verify_envelope(resign(altered),load_public(public),expected_scope=ENHANCED)
            fault_start = await client.post('/api/runs',json={'change_id':ident,'revision':1,
                'scope_id':ENHANCED,'candidate':'approval_bypasses_cap','demo':True})
            assert fault_start.status_code == 202, fault_start.text
            for _ in range(400):
                fault = (await client.get(f"/api/runs/{fault_start.json()['id']}")).json()
                if fault['state'] in ('COMPLETED','FAILED','CANCELLED'):
                    break
                await asyncio.sleep(.04)
            assert fault['state'] == 'COMPLETED' and fault['decision'] == 'BLOCK', fault
            fault_envelope = (await client.get(f"/api/runs/{fault['id']}/attestation")).json()
            assert verify_envelope(fault_envelope,load_public(public),expected_scope=ENHANCED)['stored_decision'] == 'BLOCK'
            altered = json.loads(json.dumps(envelope))
            altered['bundle']['interaction']['entries'] = altered['bundle']['interaction']['entries'][:-1]
            altered['bundle']['scoped_gate']['interaction'] = altered['bundle']['interaction']
            with __import__('pytest').raises(ValueError):
                verify_envelope(resign(altered),load_public(public),expected_scope=ENHANCED)
        app.state.engine.shutdown()
    asyncio.run(scenario())


def test_ci_expected_scope_and_build_mismatch_hold(tmp_path):
    from scripts.ci_assurance import main
    source='examples/approved_contract.json'
    assert main(['--contract',source,'--scope',ENHANCED,'--expected-scope',BASE,
                 '--output-dir',str(tmp_path/'scope')]) == 2
    assert main(['--contract',source,'--scope',ENHANCED,'--expected-build','wrong',
                 '--output-dir',str(tmp_path/'build')]) == 2
