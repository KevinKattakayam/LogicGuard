"""Security invariants at the authenticated API and signed evidence boundary."""
import asyncio
import json
from pathlib import Path
from time import monotonic

import httpx
import pytest
from backend.app.orchestration.api import create_app
from backend.app.security.attestation import generate_keypair,load_public,load_private,verify_envelope,DOMAIN
from backend.app.security import manifest as manifest_module

TOKEN='logicguard-phase6-test-token-0000000000000000'
PAYLOAD={'title':'Lower approval limit','requirement':'Reduce the refund approval limit from ₹10,000 to ₹5,000.',
         'old_limit_minor':1000000,'new_limit_minor':500000,'old_cap_minor':2000000,'new_cap_minor':2000000}

async def client_for(app):
    client=httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://testserver',timeout=20)
    response=await client.post('/api/auth/login',json={'token':TOKEN})
    assert response.status_code==200,response.text
    client.headers['x-csrf-token']=response.json()['csrf_token']
    return client

async def approved(client):
    change=(await client.post('/api/changes',json=PAYLOAD)).json()
    ident=change['id']
    analysis=(await client.post(f'/api/changes/{ident}/analysis',json={'mode':'offline'})).json()
    result=(await client.post(f'/api/changes/{ident}/experiments')).json()
    chosen={h['field']:h['hypothesis_id'] for h in analysis['analysis']['hypotheses']
            if h['value'] in ('ACTIVE_POLICY','PRESERVE_APPROVAL')}
    assert (await client.post(f'/api/changes/{ident}/selection',json={'selected':chosen})).status_code==200
    approval=await client.post(f'/api/changes/{ident}/approval',json={'event_id':'reviewed-test-event'})
    assert approval.status_code==200,approval.text
    assert approval.json()['approval']['reviewer_id']=='local-operator'
    return ident

async def wait_run(client,run_id):
    for _ in range(400):
        result=(await client.get(f'/api/runs/{run_id}')).json()
        if result['state'] in ('COMPLETED','FAILED','CANCELLED'):return result
        await asyncio.sleep(.03)
    raise AssertionError('run did not finish within polling bound')


def test_auth_csrf_and_streaming_limit(tmp_path):
    async def scenario():
        app=create_app(str(tmp_path/'security.db'),serve_frontend=False,bootstrap_token=TOKEN)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://testserver') as anonymous:
            assert (await anonymous.post('/api/changes',json=PAYLOAD)).status_code==401
            assert (await anonymous.post('/api/auth/login',json={'token':'wrong'})).status_code==401
        client=await client_for(app)
        try:
            response=await client.post('/api/changes',json=PAYLOAD,headers={'x-csrf-token':''})
            assert response.status_code==403 and response.json()['code']=='CSRF_DENIED'
            assert (await client.post('/api/changes',json=PAYLOAD,headers={'origin':'https://evil.example'})).status_code==403
            assert (await client.post('/api/changes',json=PAYLOAD,headers={'content-type':'text/plain'},content=b'{}')).status_code==415
            assert (await client.post('/api/changes',json={**PAYLOAD,'decision':'PASS'})).status_code==422
            async def chunks():
                for _ in range(5):yield b'x'*900000
            response=await client.post('/api/evidence/import',content=chunks(),headers={'content-type':'application/json'})
            assert response.status_code==413,response.text
            ident=(await client.post('/api/changes',json=PAYLOAD)).json()['id']
            response=await client.post(f'/api/changes/{ident}/approval',json={'event_id':'forbidden','reviewer_id':'forged'})
            assert response.status_code==422
            assert (await client.post('/api/auth/logout')).status_code==200
            assert (await client.post('/api/changes',json=PAYLOAD)).status_code==401
        finally:await client.aclose();app.state.engine.shutdown()
    asyncio.run(scenario())


def test_signed_evidence_trust_and_bindings(tmp_path):
    private=tmp_path/'signing.pem';public=tmp_path/'trusted.pem'
    # Key generation explicitly refuses repository paths; this test uses tmp_path.
    generate_keypair(private,public)
    async def scenario():
        app=create_app(str(tmp_path/'signed.db'),serve_frontend=False,bootstrap_token=TOKEN,
                       signing_key_path=private,trusted_key_path=public)
        client=await client_for(app)
        try:
            ident=await approved(client)
            started=(await client.post('/api/runs',json={'change_id':ident,'revision':1})).json()
            run=await wait_run(client,started['id'])
            assert run['decision']=='PASS' and run['has_attestation']
            envelope=(await client.get(f"/api/runs/{run['id']}/attestation")).json()
            assert envelope['candidate_manifest']['content_hash']==run['manifest']['content_hash']
            verified=verify_envelope(envelope,load_public(public),expected_contract=run['report']['contract_hash'],
                                     expected_candidate=run['manifest']['content_hash'])
            assert verified['trusted_release_eligible']
            inspected=await client.post('/api/evidence/verify',json=envelope)
            assert inspected.status_code==200 and inspected.json()['trusted_release_eligible'] is False
            inspector=await client.post('/api/evidence/inspect',json={
                'envelope':envelope,'expected_signer_key_id':envelope['key_id'],
                'expected_contract_hash':run['report']['contract_hash'],
                'expected_candidate_hash':run['manifest']['content_hash'],
                'expected_scope_id':'BASE_TRANSITION_V1'})
            assert inspector.status_code==200,inspector.text
            assert inspector.json()['all_supplied_bindings_match'] is True
            assert inspector.json()['trusted_release_eligible'] is False
            assert inspector.json()['release_authority'] is False
            missing=await client.post('/api/evidence/inspect',json={'envelope':envelope})
            assert missing.status_code==200 and len(missing.json()['missing_independent_expectations'])==4
            assert missing.json()['all_supplied_bindings_match'] is False
            stale=await client.post('/api/evidence/inspect',json={
                'envelope':envelope,'expected_signer_key_id':envelope['key_id'],
                'expected_contract_hash':'wrong','expected_candidate_hash':run['manifest']['content_hash'],
                'expected_scope_id':'BASE_TRANSITION_V1'})
            assert stale.status_code==200 and stale.json()['expected_contract_match'] is False
            altered=json.loads(json.dumps(envelope));altered['decision']='BLOCK'
            with pytest.raises(ValueError):verify_envelope(altered,load_public(public))
            assert (await client.post('/api/evidence/inspect',json={'envelope':altered})).status_code==409
            altered=json.loads(json.dumps(envelope));altered['bundle']['gate']['decision']='BLOCK'
            from backend.app.security.manifest import digest
            payload={k:v for k,v in altered.items() if k not in ('signature','content_digest')}
            altered['content_digest']=digest(payload)
            with pytest.raises(ValueError):verify_envelope(altered,load_public(public))
            other_private=tmp_path/'other.pem';other_public=tmp_path/'other.pub'
            generate_keypair(other_private,other_public)
            with pytest.raises(PermissionError):verify_envelope(envelope,load_public(other_public))
            mismatch=verify_envelope(envelope,load_public(public),expected_contract='stale',expected_candidate='other')
            assert not mismatch['trusted_release_eligible']
            from scripts.ci_assurance import main as ci_main
            assert ci_main(['--db',str(tmp_path/'signed.db'),'--change-id',ident,
                            '--signing-key',str(private),'--trusted-public-key',str(public),
                            '--require-trusted','--output-dir',str(tmp_path/'ci')])==0
            # Even a trusted local key cannot make incomplete required coverage valid.
            invalid=json.loads(json.dumps(envelope))
            invalid['bundle']['gate']['satisfied']=[]
            from backend.app.security.manifest import canonical
            import base64
            invalid['bundle']['content_hash']=digest({k:v for k,v in invalid['bundle'].items() if k!='content_hash'})
            invalid['bundle_digest']=digest(invalid['bundle'])
            signed_payload={k:v for k,v in invalid.items() if k not in ('signature','content_digest')}
            invalid['content_digest']=digest(signed_payload)
            invalid['signature']=base64.b64encode(load_private(private).sign(DOMAIN+canonical(signed_payload))).decode()
            with pytest.raises(ValueError):verify_envelope(invalid,load_public(public))
        finally:await client.aclose();app.state.engine.shutdown()
    asyncio.run(scenario())


def test_build_manifest_changes_with_execution_input(tmp_path,monkeypatch):
    source=tmp_path/'service.py';source.write_text('value=1\n')
    monkeypatch.setattr(manifest_module,'ROOT',tmp_path)
    monkeypatch.setattr(manifest_module,'SOURCES',('service.py',))
    first=manifest_module.build_manifest('correct')
    source.write_text('value=2\n')
    second=manifest_module.build_manifest('correct')
    assert first['content_hash']!=second['content_hash']
    with pytest.raises(ValueError):manifest_module.validate_manifest(first)


def test_running_cancel_never_publishes_pass(tmp_path):
    async def scenario():
        app=create_app(str(tmp_path/'cancel.db'),serve_frontend=False,bootstrap_token=TOKEN,test_worker_delay=3)
        client=await client_for(app)
        try:
            ident=await approved(client)
            run=(await client.post('/api/runs',json={'change_id':ident,'revision':1})).json()
            for _ in range(100):
                current=(await client.get(f"/api/runs/{run['id']}")).json()
                if current['state']=='RUNNING':break
                await asyncio.sleep(.02)
            assert current['state']=='RUNNING'
            response=await client.post(f"/api/runs/{run['id']}/cancel")
            assert response.status_code==200
            completed=await wait_run(client,run['id'])
            assert completed['state']=='CANCELLED' and completed['decision'] is None
            assert completed['has_bundle'] is False and completed['has_attestation'] is False
        finally:await client.aclose();app.state.engine.shutdown()
    asyncio.run(scenario())


@pytest.mark.parametrize('mode', ['timeout','crash'])
def test_worker_failure_never_publishes_partial_evidence(tmp_path,mode):
    async def scenario():
        app=create_app(str(tmp_path/f'{mode}.db'),serve_frontend=False,bootstrap_token=TOKEN,
                       test_worker_delay=2 if mode=='timeout' else 0,
                       worker_timeout=.2 if mode=='timeout' else 60,
                       test_worker_crash=mode=='crash')
        client=await client_for(app)
        try:
            ident=await approved(client)
            run=(await client.post('/api/runs',json={'change_id':ident,'revision':1})).json()
            result=await wait_run(client,run['id'])
            assert result['state']=='FAILED'
            assert result['error_code']==('WORKER_TIMEOUT' if mode=='timeout' else 'WORKER_FAILURE')
            assert result['decision'] is None and not result['has_bundle'] and not result['has_attestation']
        finally:await client.aclose();app.state.engine.shutdown()
    asyncio.run(scenario())
