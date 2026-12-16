"""Frozen author-created V5 evidence identity and planning cases."""
from copy import deepcopy
import asyncio
import httpx

from backend.app.orchestration.evidence_review import (
    evidence_applicability,review_plan,compare_release_evidence)
from backend.app.orchestration.review import run_review,traceability_graph
from backend.app.orchestration.api import create_app
from tests.test_v3_review import change,run


def fixture(decision='PASS',revision=2,contract_hash='contract-hash',scope='BASE_TRANSITION_V1'):
    current=change()
    report={'decision':decision,'reason_codes':[],'contract_hash':contract_hash,
            'satisfied':[],'unresolved':[],'inapplicable':[]}
    item=run(report)
    item.update(revision=revision,scope_id=scope,manifest={'content_hash':'manifest'},
                has_bundle=True,has_attestation=True)
    return current,item


def test_current_and_previous_revision_evidence_do_not_collide():
    current,item=fixture()
    assert evidence_applicability(current,item)['state']=='BOUND_TO_CURRENT_APPROVED_REVISION'
    previous=deepcopy(item);previous['revision']=1
    assert evidence_applicability(current,previous)['state']=='BOUND_TO_PREVIOUS_REVISION'
    previous['report']['contract_hash']='contract-hash'  # even identical values do not transfer revision
    assert evidence_applicability(current,previous)['state']=='BOUND_TO_PREVIOUS_REVISION'


def test_missing_identity_and_unapproved_current_revision_stay_unresolved():
    current,item=fixture()
    item['manifest']=None
    assert evidence_applicability(current,item)['state']=='EVIDENCE_IDENTITY_UNAVAILABLE'
    current['approval']=None
    assert evidence_applicability(current,item)['state']=='APPLICABILITY_UNRESOLVED'
    current,item=fixture(contract_hash='different')
    assert evidence_applicability(current,item)['state']=='APPLICABILITY_UNRESOLVED'


def test_review_plan_prioritizes_intent_and_never_changes_gate():
    current,item=fixture('HOLD')
    current['approval']=None;current['state']='NEEDS_CLARIFICATION'
    review=run_review(current,item)
    graph=traceability_graph(current,item,review,None)
    plan=review_plan(current,item,review,graph)
    assert plan['items'][0]['kind']=='RESOLVE_INTENT'
    assert plan['gate_decision']=='HOLD' and plan['release_authority'] is False
    assert any(x['kind']=='REVIEW_REQUIRED_SUBCASE' for x in plan['items'])
    assert all(x['revision']==item['revision'] for x in plan['items'])


def test_comparison_only_equates_exact_contract_and_scope():
    current,left=fixture('PASS')
    right=deepcopy(left);right['id']='run-2'
    left_review=run_review(current,left)
    right_review=run_review(current,right)
    left_graph=traceability_graph(current,left,left_review,None)
    right_graph=traceability_graph(current,right,right_review,None)
    same=compare_release_evidence(left,right,left_review,right_review,left_graph,right_graph)
    assert same['semantic_subcase_comparable'] is True
    assert same['subcase_differences']==[]
    right['report']['contract_hash']='other-contract'
    right_review=run_review(current,right)
    right_graph=traceability_graph(current,right,right_review,None)
    different=compare_release_evidence(left,right,left_review,right_review,left_graph,right_graph)
    assert different['semantic_subcase_comparable'] is False
    assert different['subcase_differences']==[]
    assert different['release_authority'] is False


def test_missing_actual_observation_does_not_become_complete_evidence():
    current,item=fixture('HOLD')
    item['report']['satisfied']=[{'obligation':'pending','subcase':'below',
        'status':'SATISFIED','reason':'retained report','trace_ids':['t1']}]
    review=run_review(current,item)
    graph=traceability_graph(current,item,review,{'content_hash':'bundle','executions':[
        {'plan':{'trace_id':'t1'},'result':{'expected':[{'accepted':True}],'actual':[None]}}]})
    row=next(x for x in graph['rows'] if x['obligation']=='pending' and x['subcase']=='below')
    assert row['status']=='SATISFIED' and row['evidence_state']=='MISSING_OBSERVATION'
    assert graph['recorded_observation_rows']==0
    plan=review_plan(current,item,review,graph)
    assert any(x['kind']=='INSPECT_OBSERVATION_LINK' for x in plan['items'])
    assert plan['release_authority'] is False


def test_authenticated_boundary_and_applicability_routes(tmp_path):
    async def scenario():
        token='v5-synthetic-review-bootstrap-token-32-characters'
        app=create_app(str(tmp_path/'v5.db'),bootstrap_token=token,serve_frontend=False)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='http://testserver',timeout=10) as client:
            body={'title':'Approval change','requirement':'Lower approval limit.',
                  'old_limit_minor':1000000,'new_limit_minor':430000,
                  'old_cap_minor':2000000,'new_cap_minor':2000000}
            assert (await client.post('/api/changes/unknown/boundaries',json={
                'revision':1,'pending_rule':'ACTIVE_POLICY'})).status_code==401
            login=await client.post('/api/auth/login',json={'token':token})
            csrf={'X-CSRF-Token':login.json()['csrf_token']}
            created=(await client.post('/api/changes',headers=csrf,json=body)).json()
            ident=created['id']
            path=f'/api/changes/{ident}/boundaries'
            assert (await client.post(path,json={'revision':1,
                'pending_rule':'ACTIVE_POLICY'})).status_code==403
            result=await client.post(path,headers=csrf,json={'revision':1,
                'pending_rule':'ACTIVE_POLICY'})
            assert result.status_code==200
            assert result.json()['boundary_amount_count']==6
            assert result.json()['release_authority'] is False
            assert (await client.post(path,headers=csrf,json={'revision':1,
                'pending_rule':'UNSUPPORTED'})).status_code==422
            applicability=(await client.get(f'/api/changes/{ident}/evidence-applicability')).json()
            assert applicability['runs']==[] and applicability['current_revision']==1
            assert (await client.get('/api/runs/unknown/review-plan')).status_code==404
        app.state.engine.shutdown()
    asyncio.run(scenario())
