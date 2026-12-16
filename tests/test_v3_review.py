"""Review projections must preserve the authoritative gate and missing evidence."""
import asyncio
import httpx

from backend.app.assurance.gate import REQUIRED
from backend.app.orchestration.api import create_app
from backend.app.orchestration.review import policy_impact, run_review


def change(approved=True):
    return {'id': 'change-1', 'revision': 2, 'title': 'Lower approval limit',
            'state': 'APPROVED' if approved else 'NEEDS_CLARIFICATION',
            'request': {'sources': [{'source_id': 'source-1', 'content_hash': 'source-hash',
                                     'text': 'Lower the refund limit.'}],
                        'draft_contract': {
                            'old_policy': {'version': 'old', 'approval_limit_minor': 1000000,
                                           'aggregate_cap_minor': 2000000, 'approver_roles': ['approver']},
                            'new_policy': {'version': 'new', 'approval_limit_minor': 430000,
                                           'aggregate_cap_minor': 2000000, 'approver_roles': ['approver']},
                            'invariants': [{'rule_id': 'NO_DUPLICATE_PAYOUT'}]}},
            'analysis': None, 'experiments': None, 'selection': None,
            'approval': {'contract_hash': 'contract-hash', 'approval_event_id': 'review-event'} if approved else None}


def run(report=None):
    return {'id': 'run-1', 'change_id': 'change-1', 'revision': 2,
            'scope_id': 'BASE_TRANSITION_V1', 'state': 'COMPLETED',
            'started_at': 'start', 'finished_at': 'finish', 'report': report,
            'has_attestation': False, 'has_bundle': False, 'manifest': None}


def test_impact_links_validated_fields_and_keeps_unchanged_rules():
    impact = policy_impact(change())
    limit, cap, roles = impact['differences']
    assert (limit['old'], limit['new'], limit['direction']) == (1000000, 430000, 'DECREASE')
    assert 'pending' in limit['obligations']
    assert cap['direction'] == 'UNCHANGED' and 'aggregate' in cap['obligations']
    assert roles['direction'] == 'UNCHANGED' and 'authorization' in roles['obligations']
    assert impact['protected_rules'] == ['NO_DUPLICATE_PAYOUT']
    assert impact['approved_contract_hash'] == 'contract-hash'


def test_missing_subcases_and_unapproved_intent_remain_gaps():
    report = {'decision': 'HOLD', 'reason_codes': ['REQUIRED_EVIDENCE_INCOMPLETE'],
              'contract_hash': 'contract-hash',
              'satisfied': [{'obligation': 'pending', 'subcase': 'below', 'status': 'SATISFIED',
                             'reason': 'matched', 'trace_ids': ['trace-1']}],
              'unresolved': [], 'inapplicable': []}
    review = run_review(change(), run(report))
    assert review['gate_decision'] == 'HOLD'
    assert review['coverage_counts']['SATISFIED'] == 1
    assert review['coverage_counts']['NOT_EVALUATED'] == sum(map(len, REQUIRED.values())) - 1
    assert any(g['code'] == 'REQUIRED_EVIDENCE_GAP' for g in review['gaps'])
    unapproved = run_review(change(False), run(None))
    assert unapproved['gate_decision'] is None
    assert any(g['code'] == 'APPROVAL_REQUIRED' for g in unapproved['gaps'])
    assert not unapproved['approval_binding_matches']


def test_confirmed_block_survives_gaps_and_report_is_not_attestation():
    report = {'decision': 'BLOCK', 'reason_codes': ['CONFIRMED_SEMANTIC_VIOLATION'],
              'contract_hash': 'contract-hash', 'satisfied': [], 'unresolved': [],
              'inapplicable': []}
    finding = {'obligation_id': 'contract:pending', 'reproduction_status': 'CONFIRMED',
               'discrepancy': {'fingerprint': 'semantic-fingerprint'}}
    review = run_review(change(), run(report), [finding])
    assert review['gate_decision'] == 'BLOCK'
    assert review['coverage_counts']['VIOLATED'] == 1
    assert review['confirmed_findings'][0]['fingerprint'] == 'semantic-fingerprint'
    assert review['release_authority'] is False
    assert review['kind'] == 'UNSIGNED_REVIEW_SUMMARY'


def test_read_only_api_requires_auth_and_exports_unsigned_summary(tmp_path):
    async def scenario():
        token = 'review-test-bootstrap-token-32-characters'
        app = create_app(str(tmp_path / 'review.db'), bootstrap_token=token,
                         serve_frontend=False)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='http://testserver', timeout=10) as client:
            assert (await client.get('/api/changes/unknown/impact')).status_code == 401
            login = await client.post('/api/auth/login', json={'token': token})
            assert login.status_code == 200
            csrf = {'X-CSRF-Token': login.json()['csrf_token']}
            created = await client.post('/api/changes', headers=csrf, json={
                'title': 'Limit change', 'requirement': 'Lower approval limit.',
                'old_limit_minor': 1000000, 'new_limit_minor': 430000,
                'old_cap_minor': 2000000, 'new_cap_minor': 2000000})
            assert created.status_code == 201
            impact = await client.get(f"/api/changes/{created.json()['id']}/impact")
            assert impact.status_code == 200
            assert impact.json()['differences'][0]['new'] == 430000
            assert (await client.get('/api/runs/unknown/review')).status_code == 404
        app.state.engine.shutdown()
    asyncio.run(scenario())
