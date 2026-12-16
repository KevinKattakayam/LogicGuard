"""Authenticated read-only capability inventory and authority separation."""
import asyncio
import hashlib
import json
import httpx
import pytest
from pydantic import ValidationError
from backend.app.orchestration.api import create_app
from backend.app.orchestration.platform_catalog import CATALOG,CapabilityCatalog
from backend.app.orchestration import platform_catalog

TOKEN='phase15-local-test-token-0000000000000000'


def test_catalog_is_authenticated_read_only_and_cannot_promote_research(tmp_path):
    async def scenario():
        app=create_app(str(tmp_path/'catalog.db'),bootstrap_token=TOKEN,
                       serve_frontend=False,demo_mode=True)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='http://testserver',timeout=20) as client:
            assert (await client.get('/api/platform/capabilities')).status_code==401
            login=await client.post('/api/auth/login',json={'token':TOKEN})
            assert login.status_code==200
            client.headers['x-csrf-token']=login.json()['csrf_token']
            response=await client.get('/api/platform/capabilities')
            assert response.status_code==200
            data=response.json()
            assert {x['id'] for x in data['authoritative']}=={
                'BASE_TRANSITION_V1','ENHANCED_INTERACTION_V2'}
            assert all(x['release_authority'] for x in data['authoritative'])
            assert all(x['release_authority'] is False for x in data['experimental']+data['historical'])
            assert data['experimental_evidence_release_eligible'] is False
            assert data['imported_evidence_release_eligible'] is False
            case_response=await client.get('/api/platform/research-cases/oscar-e1-r1')
            assert case_response.status_code==200
            case=case_response.json()
            assert case['release_authority'] is False
            assert case['execution']['history_records']==40
            assert case['semantic_observation']['finding_records']==2
            assert case['semantic_observation']['distinct_scenario_findings']==1
            assert case['logicguard_attributable_detection_count']==0
            worlds=(await client.get('/api/platform/research-cases/four-world')).json()
            assert worlds['release_authority'] is False
            assert len(worlds['cases'])==4
            shared=next(x for x in worlds['cases'] if x['case_id']=='refund_shared')
            assert shared['worlds']['updated_reference']['final_observation']==shared['worlds']['updated_target']['final_observation']
            assert shared['worlds']['updated_reference']['property']['status']=='VIOLATED'
            assert shared['worlds']['updated_target']['property']['status']=='VIOLATED'
            matched=(await client.get('/api/platform/research-cases/oarcda-matched')).json()
            assert matched['release_authority'] is False
            assert matched['target_fault_rows']==16
            assert matched['correct_target_rows']==24
            assert matched['oracles']['oracle_audited_relational']['negative_unresolved']==12
            assert matched['response_ablation']['all_final_states_equal_without_response'] is True
            assert (await client.post('/api/platform/research-cases/oscar-e1-r1',json={
                'release_authority':True})).status_code==405
            assert (await client.post('/api/platform/research-cases/four-world',json={
                'release_authority':True})).status_code==405
            assert (await client.post('/api/platform/research-cases/oarcda-matched',json={
                'release_authority':True})).status_code==405
            assert {x['id'] for x in data['experimental']} >= {
                'concurrent','ai_discovery','alignment','adapter','correction','multi_policy'}
            assert not any('api_key' in str(x).lower() or 'response_body' in str(x).lower()
                           for x in data['experimental'])
            assert (await client.post('/api/platform/capabilities',json={
                'release_authority':True})).status_code==405
            change=await client.post('/api/changes',json={
                'title':'Synthetic policy change',
                'requirement':'Reduce the refund approval limit from ₹10,000 to ₹5,000.',
                'old_limit_minor':1000000,'new_limit_minor':500000,
                'old_cap_minor':2000000,'new_cap_minor':2000000})
            assert change.status_code==201
            assert (await client.post('/api/runs',json={
                'change_id':change.json()['id'],'revision':1,
                'candidate':'multi_policy'})).status_code==403
            experimental={'experimental_scope':'MULTI_POLICY_HISTORY_EXPERIMENT_V1',
                          'status':'MATCH','signed_release_authority':False}
            imported=await client.post('/api/evidence/import',json=experimental)
            assert imported.status_code>=400
        app.state.engine.shutdown()
    asyncio.run(scenario())


def test_catalog_schema_rejects_experimental_release_promotion():
    record=json.loads(CATALOG.model_dump_json())
    record['experimental'][0]['release_authority']=True
    with pytest.raises(ValidationError,match='cannot promote'):
        CapabilityCatalog.model_validate_json(json.dumps(record))


def test_external_case_does_not_invent_local_integrity_when_artifacts_are_absent(tmp_path,monkeypatch):
    index=json.loads(platform_catalog.EXTERNAL_CASE_INDEX.read_text())
    index['evidence_root']=str(tmp_path/'missing'/'attempt'/'evidence')
    temporary=tmp_path/'index.json'
    temporary.write_text(json.dumps(index))
    monkeypatch.setattr(platform_catalog,'EXTERNAL_CASE_INDEX',temporary)
    case=platform_catalog.public_external_case()
    assert case['release_authority'] is False
    assert case['local_digest_checks']['execution_summary'] is False
    assert case['local_digest_checks']['post_execution_supplement'] is False


def test_matched_research_rejects_altered_result_even_with_unchanged_manifest(tmp_path,monkeypatch):
    source=platform_catalog.MATCHED_DIR
    for name in ('primary.json','comparison.json','SHA256SUMS'):
        (tmp_path/name).write_bytes((source/name).read_bytes())
    row=json.loads((tmp_path/'comparison.json').read_text())
    row['experiment_b']['summary']['oracle_audited_relational']['false_positives']=99
    (tmp_path/'comparison.json').write_text(json.dumps(row))
    monkeypatch.setattr(platform_catalog,'MATCHED_DIR',tmp_path)
    with pytest.raises(ValueError,match='digest mismatch'):
        platform_catalog.public_matched_research()


def test_matched_research_rejects_rehashed_but_unbound_primary_identity(tmp_path,monkeypatch):
    source=platform_catalog.MATCHED_DIR
    primary=(source/'primary.json').read_bytes()
    comparison=json.loads((source/'comparison.json').read_text())
    comparison['primary_sha256']='0'*64
    changed=json.dumps(comparison,sort_keys=True).encode()
    (tmp_path/'primary.json').write_bytes(primary)
    (tmp_path/'comparison.json').write_bytes(changed)
    (tmp_path/'SHA256SUMS').write_text(
        hashlib.sha256(primary).hexdigest()+'  primary.json\n'+
        hashlib.sha256(changed).hexdigest()+'  comparison.json\n')
    monkeypatch.setattr(platform_catalog,'MATCHED_DIR',tmp_path)
    with pytest.raises(ValueError,match='protocol binding mismatch'):
        platform_catalog.public_matched_research()
