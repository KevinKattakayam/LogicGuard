"""Advisory, version-bound evidence applicability and review planning."""
from __future__ import annotations


def evidence_applicability(current: dict, run: dict) -> dict:
    if run['change_id'] != current['id']:
        raise ValueError('run belongs to another change request')
    approval = current.get('approval')
    report = run.get('report')
    identity_available = bool(report and run.get('manifest') and run.get('has_bundle'))
    if run['revision'] != current['revision']:
        state, reason = ('BOUND_TO_PREVIOUS_REVISION',
                         'The run is bound to an earlier stored revision; policy-value similarity does not transfer approval or evidence.')
    elif not approval:
        state, reason = ('APPLICABILITY_UNRESOLVED',
                         'The current revision has no approved contract identity.')
    elif not identity_available:
        state, reason = ('EVIDENCE_IDENTITY_UNAVAILABLE',
                         'A completed report, measured build manifest or local evidence bundle is unavailable.')
    elif report['contract_hash'] != approval['contract_hash']:
        state, reason = ('APPLICABILITY_UNRESOLVED',
                         'The recorded report contract identity differs from the current approval.')
    else:
        state, reason = ('BOUND_TO_CURRENT_APPROVED_REVISION',
                         'Revision and approved contract identities match this locally retained run.')
    return {'run_id': run['id'], 'run_revision': run['revision'],
            'current_revision': current['revision'], 'state': state, 'reason': reason,
            'identity_state': 'AVAILABLE' if identity_available else 'EVIDENCE_IDENTITY_UNAVAILABLE',
            'contract_hash': report['contract_hash'] if report else None,
            'candidate_manifest_hash': (run.get('manifest') or {}).get('content_hash'),
            'scope_id': run['scope_id'], 'gate_decision': report['decision'] if report else None,
            'has_signed_attestation': run['has_attestation']}


def review_plan(change: dict, run: dict, review: dict, graph: dict) -> dict:
    """Order existing review actions; never execute one or alter the gate."""
    items = []
    def add(priority, kind, obligation, subcase, expected, recorded, reason, action, prerequisites):
        items.append({'priority': priority, 'kind': kind, 'obligation': obligation,
                      'subcase': subcase, 'expected_evidence': expected,
                      'recorded_evidence': recorded, 'reason': reason,
                      'supported_action': action, 'prerequisites': prerequisites,
                      'revision': run['revision'], 'approval_state': change['state']})
    if not change.get('approval'):
        add(1, 'RESOLVE_INTENT', None, None, 'approved contract bound to this revision', [],
            'No human-approved interpretation is recorded.',
            'Review supported experiments, select interpretations and approve this revision.',
            ['authenticated reviewer', 'complete required clarification'])
    elif not review['approval_binding_matches'] and review['gate_decision']:
        add(1, 'CHECK_IDENTITY_BINDING', None, None, 'matching approval and run contract identities',
            [review['approved_contract_hash'], (run.get('report') or {}).get('contract_hash')],
            'Retained approval and run identities differ.',
            'Inspect the exact historical revision and start a new authorized run.',
            ['approved current revision'])
    if review['gate_decision'] == 'BLOCK':
        add(1, 'REVIEW_CONFIRMED_VIOLATION', None, None, 'replay-confirmed semantic finding',
            [f['fingerprint'] for f in review['confirmed_findings']],
            'The existing gate returned BLOCK; further coverage cannot convert this run to PASS.',
            'Inspect the original and reduced witness, then use the existing fresh replay control.',
            ['completed run', 'retained finding evidence'])
    elif review['gate_decision'] == 'HOLD':
        for row in graph['rows']:
            if row['source'] == 'FINDING' or row['status'] not in (
                    'UNRESOLVED', 'NOT_EVALUATED', 'NOT_PLANNED', 'PLANNED', 'INCOMPATIBLE'):
                continue
            add(2, 'REVIEW_REQUIRED_SUBCASE', row['obligation'], row['subcase'],
                'compatible trace with complete reference and candidate observations',
                row['trace_ids'], row['reason'],
                'Inspect retained observations and budget; run authorized verification after resolving the gap.',
                ['approved exact revision', 'supported verification scope'])
    for row in graph['rows']:
        if row['source'] != 'FINDING' and row['status'] == 'SATISFIED' and row['evidence_state'] != 'RECORDED':
            add(3, 'INSPECT_OBSERVATION_LINK', row['obligation'], row['subcase'],
                'complete linked reference and candidate observations', row['trace_ids'],
                f"Gate-classified satisfaction has {row['evidence_state'].lower()} in this traceability projection.",
                'Inspect the retained bundle and linked trace; this advisory projection does not revise the gate.',
                ['retained evidence bundle'])
    if review['gate_decision'] is None and change.get('approval'):
        add(2, 'WAIT_FOR_COMPLETED_RUN', None, None, 'completed gate report', [],
            f"Run lifecycle is {run['state']}.", 'Wait for completion or inspect the worker error.',
            ['started authorized run'])
    items.sort(key=lambda item:(item['priority'],item['kind'],item['obligation'] or '',item['subcase'] or ''))
    return {'schema_version': 1, 'kind': 'ADVISORY_ASSURANCE_REVIEW_PLAN',
            'release_authority': False, 'run_id': run['id'], 'revision': run['revision'],
            'gate_decision': review['gate_decision'], 'items': items,
            'limitation': 'Checklist actions are advisory. Only authenticated approval and a new validated run can change future gate evidence.'}


def compare_release_evidence(left: dict, right: dict, left_review: dict,
                             right_review: dict, left_graph: dict, right_graph: dict) -> dict:
    if left['change_id'] != right['change_id']:
        raise ValueError('comparison requires runs from the same change request')
    same_contract = bool(left_review['approved_contract_hash'] and
                         left_review['approved_contract_hash'] == right_review['approved_contract_hash'])
    same_scope = left['scope_id'] == right['scope_id']
    comparable = same_contract and same_scope and left_review['approval_binding_matches'] and right_review['approval_binding_matches']
    def summary(run, review, graph):
        rows=[r for r in graph['rows'] if r['source'] != 'FINDING']
        return {'run_id': run['id'], 'revision': run['revision'],
                'contract_hash': review['approved_contract_hash'], 'scope_id': run['scope_id'],
                'gate_decision': review['gate_decision'],
                'required_denominator': graph['required_denominator'],
                'status_counts': {state:sum(r['status']==state for r in rows) for state in
                    ('SATISFIED','VIOLATED','UNRESOLVED','NOT_EVALUATED','INAPPLICABLE')},
                'recorded_observation_rows': graph['recorded_observation_rows'],
                'confirmed_replay_count': len(review['confirmed_findings']),
                'candidate_manifest_hash': review['candidate_manifest_hash'],
                'has_signed_attestation': review['has_signed_attestation']}
    differences=[]
    if comparable:
        left_rows={(r['source'],r['obligation'],r['subcase']):r for r in left_graph['rows'] if r['source']!='FINDING'}
        right_rows={(r['source'],r['obligation'],r['subcase']):r for r in right_graph['rows'] if r['source']!='FINDING'}
        for key in sorted(left_rows.keys() | right_rows.keys()):
            a,b=left_rows.get(key),right_rows.get(key)
            if a is None or b is None or (a['status'],a['evidence_state']) != (b['status'],b['evidence_state']):
                differences.append({'source':key[0], 'obligation':key[1], 'subcase':key[2],
                                    'left_status':a['status'] if a else 'NOT_RECORDED',
                                    'right_status':b['status'] if b else 'NOT_RECORDED',
                                    'left_evidence_state':a['evidence_state'] if a else 'EVIDENCE_UNAVAILABLE',
                                    'right_evidence_state':b['evidence_state'] if b else 'EVIDENCE_UNAVAILABLE'})
    return {'schema_version': 1, 'kind': 'ADVISORY_RELEASE_EVIDENCE_COMPARISON',
            'release_authority': False, 'change_id': left['change_id'],
            'left': summary(left,left_review,left_graph),
            'right': summary(right,right_review,right_graph),
            'semantic_subcase_comparable': comparable,
            'comparison_reason': ('Exact approved contract and release scope match.' if comparable else
                'Contract identity, approval binding or scope differs; counts are descriptive and subcase semantics are not equated.'),
            'subcase_differences': differences,
            'limitation': 'Stored run comparison does not create new candidate observations or a release decision.'}
