"""The trust projection cannot manufacture clause or evidence authority."""
from copy import deepcopy
import asyncio
import httpx

from backend.app.orchestration.trust_graph import build_trust_graph
from backend.app.orchestration.review import run_review
from backend.app.orchestration.api import create_app
from tests.test_v3_review import change, run
from tests.integration.test_phase6_security import TOKEN, PAYLOAD, approved, client_for


def fixture():
    historical = change()
    historical['contract'] = {'clauses': [{'subject': 'pending', 'rule': 'ACTIVE_POLICY'}]}
    record = run({'decision': 'HOLD', 'reason_codes': ['REQUIRED_EVIDENCE_INCOMPLETE'],
                  'contract_hash': 'contract-hash', 'satisfied': [], 'unresolved': [],
                  'inapplicable': []})
    review = run_review(historical, record)
    catalogue = {'change_id': 'change-1', 'revision': 2, 'catalogue_identity': 'catalogue',
                 'interpretations': [{'id': 'active'}],
                 'questions': [{'id': 'pending', 'answers': {'active': 'ACTIVE_POLICY'}}],
                 'cases': [{'case_id': 'pending-case', 'outcomes': {'active': [True, 'APPROVED']}}]}
    feedback = [{'id': 'feedback-1', 'change_id': 'change-1', 'revision': 2,
                 'catalogue_hash': 'catalogue', 'interpretation_id': 'active',
                 'question_id': 'pending', 'answer': 'ACTIVE_POLICY', 'stance': 'AGREE'}]
    link = {'id': 'link-1', 'change_id': 'change-1', 'revision': 2,
            'feedback_id': 'feedback-1', 'catalogue_hash': 'catalogue',
            'interpretation_id': 'active', 'question_id': 'pending',
            'answer': 'ACTIVE_POLICY', 'contract_hash': 'contract-hash',
            'approval_event_id': 'review-event', 'relation': 'CONFIRM'}
    trace = {'rows': [{'source': 'BASE', 'obligation': 'pending', 'subcase': 'below',
                       'status': 'NOT_EVALUATED', 'evidence_state': 'EVIDENCE_UNAVAILABLE',
                       'observations': []}]}
    return historical, record, review, catalogue, feedback, link, trace


def project(current=None, feedback=None, links=None, trace=None):
    change_row, record, review, catalogue, base_feedback, link, base_trace = fixture()
    return build_trust_graph(change_row, current or change_row, record, review,
                             trace or base_trace, catalogue,
                             base_feedback if feedback is None else feedback,
                             [link] if links is None else links, None)


def test_exact_link_has_source_and_never_creates_a_gate_decision():
    result = project()
    assert result['kind'] == 'ADVISORY_ASSURANCE_TRUST_GRAPH'
    assert result['release_authority'] is False and result['stored_gate_decision'] == 'HOLD'
    assert any(edge['relationship'] == 'REFERS_TO_APPROVED_CLAUSE' and
               edge['state'] == 'CONFIRM' for edge in result['edges'])
    assert all(edge['source_record'] and edge['reason'] for edge in result['edges'])
    assert any(node['kind'] == 'REFERENCE_EXPECTATION' and node['state'] == 'REFERENCE_ONLY'
               for node in result['nodes'])
    assert any(issue['code'] == 'EVIDENCE_ARTIFACT_UNAVAILABLE' for issue in result['issues'])


def test_missing_and_historical_associations_remain_visible():
    missing = project(links=[])
    assert any(issue['code'] == 'CLAUSE_ASSOCIATION_UNESTABLISHED' for issue in missing['issues'])
    assert not any(edge['relationship'] == 'REFERS_TO_APPROVED_CLAUSE' for edge in missing['edges'])
    historical = project(current={**fixture()[0], 'revision': 3})
    assert any(node['kind'] == 'CLAUSE_ASSOCIATION' and node['state'] == 'HISTORICAL'
               for node in historical['nodes'])
    assert any(edge['relationship'] == 'REFERS_TO_APPROVED_CLAUSE' and
               edge['state'] == 'HISTORICAL' for edge in historical['edges'])


def test_inconsistent_link_and_missing_observation_are_not_established():
    _, _, _, _, _, link, trace = fixture()
    altered = deepcopy(link)
    altered['contract_hash'] = 'other-contract'
    trace['rows'][0]['observations'] = [{'trace_id': 'trace-1', 'state': 'MISSING_OBSERVATION',
                                         'observation_count': 0}]
    result = project(links=[altered], trace=trace)
    assert any(issue['code'] == 'ASSOCIATION_BINDING_MISMATCH' for issue in result['issues'])
    assert not any(edge['relationship'] == 'REFERS_TO_APPROVED_CLAUSE' for edge in result['edges'])
    assert any(node['kind'] == 'RETAINED_OBSERVATION' and node['state'] == 'MISSING_OBSERVATION'
               for node in result['nodes'])


def test_authenticated_read_only_graph_and_unsigned_dossier_projection(tmp_path):
    async def scenario():
        app = create_app(str(tmp_path / 'graph.db'), bootstrap_token=TOKEN, serve_frontend=False)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='http://testserver') as anonymous:
            assert (await anonymous.get('/api/runs/unknown/trust-graph')).status_code == 401
        client = await client_for(app)
        try:
            change_id = await approved(client)
            run_id = app.state.engine.store.create_run(change_id, 1, 'correct')
            route = f'/api/runs/{run_id}/trust-graph'
            response = await client.get(route)
            assert response.status_code == 200, response.text
            graph = response.json()
            assert graph['release_authority'] is False and graph['stored_gate_decision'] is None
            assert any(issue['code'] == 'GATE_RESULT_UNAVAILABLE' for issue in graph['issues'])
            assert (await client.post(route, json={})).status_code == 405
            dossier = await client.get(f'/api/runs/{run_id}/dossier')
            assert dossier.status_code == 200, dossier.text
            assert dossier.json()['signed'] is False and dossier.json()['release_authority'] is False
            assert dossier.json()['assurance_trust_graph_summary']['node_count'] == len(graph['nodes'])
            assert dossier.json()['reference_disagreement_status'] == 'NOT_EVALUATED_FOR_THIS_RUN'
            revised = await client.post(f'/api/changes/{change_id}/revisions', json={
                **PAYLOAD, 'expected_revision': 1, 'new_limit_minor': 420000})
            assert revised.status_code == 201, revised.text
            assert (await client.get(route)).json()['current_revision'] == 2
        finally:
            await client.aclose()
            app.state.engine.shutdown()
    asyncio.run(scenario())
