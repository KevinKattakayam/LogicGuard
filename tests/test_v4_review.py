import asyncio
import httpx

from backend.app.orchestration.api import create_app
from backend.app.orchestration.review import run_review,traceability_graph
from tests.test_v3_review import change,run


def test_block_keeps_unexecuted_coverage_but_does_not_create_hold_tasks():
    report={'decision':'BLOCK','reason_codes':['CONFIRMED_SEMANTIC_VIOLATION'],
            'contract_hash':'contract-hash','satisfied':[],'unresolved':[],
            'inapplicable':[]}
    review=run_review(change(),run(report))
    assert review['gate_decision']=='BLOCK'
    assert review['required_coverage_denominator']==len(review['coverage'])
    assert all(row['status']=='NOT_EVALUATED' for row in review['coverage'])
    assert not any(g['code']=='REQUIRED_EVIDENCE_GAP' for g in review['gaps'])


def test_traceability_requires_exact_execution_and_observations():
    report={'decision':'HOLD','reason_codes':['REQUIRED_EVIDENCE_INCOMPLETE'],
            'contract_hash':'contract-hash',
            'satisfied':[{'obligation':'pending','subcase':'below','status':'SATISFIED',
                          'reason':'matched','trace_ids':['trace-1']}],
            'unresolved':[],'inapplicable':[]}
    fixture=run(report)
    review=run_review(change(),fixture)
    graph=traceability_graph(change(),fixture,review,
        {'content_hash':'bundle-hash','executions':[{'plan':{'trace_id':'trace-1'},
         'result':{'expected':[{'accepted':True}], 'actual':[None]}}]})
    row=next(x for x in graph['rows'] if x['obligation']=='pending' and x['subcase']=='below')
    assert row['evidence_state']=='MISSING_OBSERVATION'
    assert graph['required_denominator']==review['required_coverage_denominator']
    assert graph['release_authority'] is False
    assert any(e['relationship']=='SUPPORTED_CONTRACT_GRAMMAR' for e in graph['edges'])
    graph=traceability_graph(change(),fixture,review,None)
    row=next(x for x in graph['rows'] if x['subcase']=='below')
    assert row['evidence_state']=='EVIDENCE_UNAVAILABLE'


def test_authenticated_simulation_and_revision_history_are_read_only(tmp_path):
    async def scenario():
        token='v4-review-bootstrap-token-at-least-32-characters'
        app=create_app(str(tmp_path/'v4.db'),bootstrap_token=token,serve_frontend=False)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='http://testserver',timeout=10) as client:
            body={'title':'Lower limit','requirement':'Lower refund approval limit.',
                  'old_limit_minor':1000000,'new_limit_minor':430000,
                  'old_cap_minor':2000000,'new_cap_minor':2000000}
            assert (await client.post('/api/changes',json=body)).status_code==401
            login=await client.post('/api/auth/login',json={'token':token})
            csrf={'X-CSRF-Token':login.json()['csrf_token']}
            created=(await client.post('/api/changes',json=body,headers=csrf)).json()
            ident=created['id']
            path=f'/api/changes/{ident}/simulate'
            assert (await client.post(path,json={'revision':1,'amount_minor':430001,
                'pending_rule':'ACTIVE_POLICY'})).status_code==403
            simulated=await client.post(path,headers=csrf,json={'revision':1,
                'amount_minor':430001,'pending_rule':'ACTIVE_POLICY'})
            assert simulated.status_code==200
            assert simulated.json()['candidate_executed'] is False
            assert (await client.post(path,headers=csrf,json={'revision':1,
                'amount_minor':430001,'pending_rule':'IGNORE_ALL'})).status_code==422
            revised=(await client.post(f'/api/changes/{ident}/revisions',headers=csrf,
                json={**body,'expected_revision':1,'new_limit_minor':500000})).json()
            assert revised['revision']==2
            history=(await client.get(f'/api/changes/{ident}/history')).json()
            assert [x['revision'] for x in history['revisions']]==[1,2]
            assert history['revisions'][0]['new_policy']['approval_limit_minor']==430000
            assert history['revisions'][1]['new_policy']['approval_limit_minor']==500000
            assert (await client.get('/api/runs/unknown/traceability')).status_code==404
        app.state.engine.shutdown()
    asyncio.run(scenario())
