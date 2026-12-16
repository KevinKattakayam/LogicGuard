"""Read-only business-change review projection; never computes a release verdict."""
from __future__ import annotations

from backend.app.assurance.gate import REQUIRED
from backend.app.planner.analysis import SPECS

FIELDS = ('approval_limit_minor', 'aggregate_cap_minor', 'approver_roles')


def policy_impact(change: dict) -> dict:
    draft = change['request']['draft_contract']
    old, new = draft['old_policy'], draft['new_policy']
    approval = change.get('approval')
    linked = {field: tuple(name for name, _, fields, *_ in SPECS if field in fields)
              for field in FIELDS}
    differences = []
    for field in FIELDS:
        before, after = old[field], new[field]
        direction = ('UNCHANGED' if before == after else
                     'INCREASE' if isinstance(before, int) and after > before else
                     'DECREASE' if isinstance(before, int) else 'CHANGED')
        differences.append({'field': field, 'old': before, 'new': after,
                            'direction': direction,
                            'obligations': linked[field],
                            'relationship': 'SUPPORTED_CONTRACT_FIELD' if linked[field] else 'UNKNOWN'})
    return {'schema_version': 1, 'kind': 'POLICY_IMPACT_REVIEW',
            'change_id': change['id'], 'revision': change['revision'],
            'source': [{'source_id': s['source_id'], 'content_hash': s['content_hash'],
                        'text': s['text']} for s in change['request']['sources']],
            'old_policy_version': old['version'], 'new_policy_version': new['version'],
            'differences': differences,
            'protected_rules': [x['rule_id'] for x in draft['invariants']],
            'analysis_mode': change['analysis']['provider_id'] if change.get('analysis') else None,
            'ambiguities': change['analysis']['ambiguities'] if change.get('analysis') else [],
            'selected_interpretations': change.get('selection') or {},
            'experiments': (change.get('experiments') or {}).get('experiments', []),
            'approval_state': change['state'],
            'approved_contract_hash': approval['contract_hash'] if approval else None,
            'limitation': 'Dependencies come from the supported refund contract grammar; '
                          'unlisted business impacts are unknown. Experiments are reference simulations, '
                          'not candidate verification or approval.'}


def _coverage_rows(report: dict | None, findings: list[dict], scope_id: str) -> list[dict]:
    rows: dict[tuple[str, str, str], dict] = {}
    if report:
        for bucket in ('satisfied', 'unresolved', 'inapplicable'):
            for item in report.get(bucket, []):
                key = ('BASE', item['obligation'], item['subcase'])
                rows[key] = {'source': 'BASE', 'obligation': key[1], 'subcase': key[2],
                             'status': item['status'], 'reason': item['reason'],
                             'trace_ids': item.get('trace_ids', []), 'finding_fingerprints': []}
    for name, cases in REQUIRED.items():
        for subcase in cases:
            key = ('BASE', name, subcase)
            rows.setdefault(key, {'source': 'BASE', 'obligation': name, 'subcase': subcase,
                                  'status': 'NOT_EVALUATED', 'reason': 'no retained subcase record',
                                  'trace_ids': [], 'finding_fingerprints': []})
    if scope_id == 'ENHANCED_INTERACTION_V2':
        interaction = (report or {}).get('interaction')
        if interaction is None:
            key = ('INTERACTION', 'required_interactions', 'scope')
            rows[key] = {'source': key[0], 'obligation': key[1], 'subcase': key[2],
                         'status': 'NOT_EVALUATED', 'reason': 'required interaction report missing',
                         'trace_ids': [], 'finding_fingerprints': []}
        else:
            for item in interaction.get('entries', []):
                obligation = item['obligation']
                key = ('INTERACTION', obligation['id'], 'compound')
                plan = obligation.get('plan')
                rows[key] = {'source': key[0], 'obligation': key[1], 'subcase': key[2],
                             'status': item['status'], 'reason': item['reason'],
                             'trace_ids': [plan['trace_id']] if plan else [],
                             'finding_fingerprints': []}
    for finding in findings:
        discrepancy = finding.get('discrepancy', {})
        fingerprint = discrepancy.get('fingerprint')
        if finding.get('reproduction_status') != 'CONFIRMED' or not fingerprint:
            continue
        name = finding['obligation_id'].rsplit(':', 1)[-1]
        key = ('FINDING', name, 'confirmed_violation')
        row = rows.setdefault(key, {'source': key[0], 'obligation': name,
                                    'subcase': key[2], 'status': 'VIOLATED',
                                    'reason': 'replay-confirmed semantic discrepancy',
                                    'trace_ids': [], 'finding_fingerprints': []})
        if fingerprint not in row['finding_fingerprints']:
            row['finding_fingerprints'].append(fingerprint)
    return [rows[key] for key in sorted(rows)]


def run_review(change: dict, run: dict, findings: list[dict] | None = None) -> dict:
    """Project retained records; the copied gate decision remains the only verdict."""
    findings = findings or []
    report = run.get('report')
    approval = change.get('approval')
    binding = bool(approval and report and
                   approval['contract_hash'] == report['contract_hash'] and
                   change['revision'] == run['revision'] and change['id'] == run['change_id'])
    coverage = _coverage_rows(report, findings, run['scope_id'])
    gaps = []
    if not approval:
        gaps.append({'code': 'APPROVAL_REQUIRED', 'obligation': None,
                     'explanation': 'This revision has no recorded human approval.',
                     'expected_evidence': 'authenticated approval for this exact requirement and contract revision',
                     'recorded_evidence': [], 'revision': run['revision'],
                     'approval_status': change['state'],
                     'next_step': 'Review the reference experiments, select required interpretations, then approve this revision.'})
    elif report and not binding:
        gaps.append({'code': 'APPROVAL_BINDING_MISMATCH', 'obligation': None,
                     'explanation': 'Retained approval and run contract identities do not match.',
                     'expected_evidence': 'matching approved contract hash and revision',
                     'recorded_evidence': [report['contract_hash']], 'revision': run['revision'],
                     'approval_status': change['state'],
                     'next_step': 'Inspect the historical revision and run identities; start a new run for the approved revision.'})
    if not report:
        gaps.append({'code': 'NO_COMPLETED_REPORT', 'obligation': None,
                     'explanation': f"Run lifecycle is {run['state']}; no completed gate report is available.",
                     'expected_evidence': 'completed validated gate report',
                     'recorded_evidence': [], 'revision': run['revision'],
                     'approval_status': change['state'],
                     'next_step': 'Wait for completion or review the run error before retrying.'})
    for item in coverage:
        # BLOCK already has a replay-confirmed reason. The gate may stop before
        # collecting unrelated subcases; keep their state visible, not a HOLD task.
        if report and report['decision'] == 'BLOCK':
            continue
        if item['status'] not in ('UNRESOLVED', 'NOT_PLANNED', 'PLANNED', 'INCOMPATIBLE', 'NOT_EVALUATED'):
            continue
        gaps.append({'code': 'REQUIRED_EVIDENCE_GAP', 'obligation': item['obligation'],
                     'subcase': item['subcase'], 'status': item['status'],
                     'explanation': item['reason'],
                     'expected_evidence': 'compatible trace with complete reference and candidate observations',
                     'recorded_evidence': item['trace_ids'], 'revision': run['revision'],
                     'approval_status': change['state'],
                     'next_step': 'Inspect the linked trace and observations; review the declared budget and compatibility before another bounded run.'})
    if report and report['decision'] == 'BLOCK' and not any(
            f.get('reproduction_status') == 'CONFIRMED' for f in findings):
        gaps.append({'code': 'REPLAY_RECORD_UNAVAILABLE', 'obligation': None,
                     'explanation': 'The retained BLOCK report has no confirmed finding in this review input.',
                     'expected_evidence': 'replay-confirmed finding in the run evidence bundle',
                     'recorded_evidence': [], 'revision': run['revision'],
                     'approval_status': change['state'],
                     'next_step': 'Inspect the original evidence bundle and gate reason codes; do not use this summary as authority.'})
    if report and report['decision'] == 'HOLD' and not gaps:
        gaps.append({'code': 'UNCLASSIFIED_HOLD', 'obligation': None,
                     'explanation': 'The gate returned HOLD without a classified subcase gap in this projection.',
                     'next_step': 'Inspect the gate reason codes and raw evidence.'})
    return {'schema_version': 1, 'kind': 'UNSIGNED_REVIEW_SUMMARY',
            'release_authority': False, 'run_id': run['id'],
            'change_id': change['id'], 'revision': run['revision'],
            'business_change': change['title'],
            'requirement_source_hashes': [s['content_hash'] for s in change['request']['sources']],
            'old_policy_version': change['request']['draft_contract']['old_policy']['version'],
            'new_policy_version': change['request']['draft_contract']['new_policy']['version'],
            'approval_state': change['state'],
            'approval_event_id': approval['approval_event_id'] if approval else None,
            'approved_contract_hash': approval['contract_hash'] if approval else None,
            'approval_binding_matches': binding, 'scope_id': run['scope_id'],
            'candidate_manifest_hash': (run.get('manifest') or {}).get('content_hash'),
            'lifecycle': run['state'], 'started_at': run['started_at'],
            'finished_at': run.get('finished_at'),
            'gate_decision': report['decision'] if report else None,
            'gate_reason_codes': report['reason_codes'] if report else [],
            'coverage': coverage, 'coverage_counts': {
                state: sum(item['status'] == state for item in coverage)
                for state in ('SATISFIED', 'VIOLATED', 'INAPPLICABLE', 'UNRESOLVED',
                              'NOT_PLANNED', 'PLANNED', 'INCOMPATIBLE', 'NOT_EVALUATED')},
            'required_coverage_denominator': sum(row['source'] != 'FINDING' for row in coverage),
            'confirmed_findings': [{'obligation_id': f['obligation_id'],
                                    'fingerprint': f['discrepancy']['fingerprint'],
                                    'reproduction_status': f['reproduction_status']}
                                   for f in findings if f.get('reproduction_status') == 'CONFIRMED'
                                   and f.get('discrepancy', {}).get('fingerprint')],
            'gaps': gaps, 'has_signed_attestation': run['has_attestation'],
            'has_evidence_bundle': run['has_bundle'],
            'limitation': 'This unsigned summary projects locally retained records. It is not a signed '
                          'attestation, a new gate decision, or proof of complete correctness.'}


def traceability_graph(change: dict, run: dict, review: dict, bundle: dict | None) -> dict:
    """Version-bound links; an absent observation never becomes satisfied."""
    root = f"change:{change['id']}:r{run['revision']}"
    contract = f"contract:{review['approved_contract_hash'] or 'unapproved'}"
    nodes = [
        {'id': root, 'kind': 'REQUIREMENT_REVISION', 'label': change['title'],
         'state': change['state']},
        {'id': contract, 'kind': 'CONTRACT', 'label': review['approved_contract_hash'],
         'state': 'BOUND' if review['approval_binding_matches'] else 'UNRESOLVED'},
        {'id': f"decision:{run['id']}", 'kind': 'RELEASE_DECISION',
         'label': review['gate_decision'], 'state': review['gate_decision'] or 'NOT_EVALUATED'},
    ]
    edges = [{'from': root, 'to': contract, 'relationship':
              'APPROVED_REVISION' if review['approval_binding_matches'] else 'UNKNOWN'}]
    for source in change['request']['sources']:
        source_id = f"source:{source['content_hash']}"
        nodes.append({'id': source_id, 'kind': 'REQUIREMENT_SOURCE',
                      'label': source['source_id'], 'state': 'TEXT_GROUNDED'})
        edges.append({'from': source_id, 'to': root, 'relationship': 'SOURCE_OF_REVISION'})
    executions = {e.get('plan', {}).get('trace_id'): e for e in (bundle or {}).get('executions', [])}
    finding_ids = {f.get('discrepancy', {}).get('fingerprint') for f in (bundle or {}).get('findings', [])}
    rows = []
    for row in review['coverage']:
        obligation_id = f"obligation:{row['source']}:{row['obligation']}"
        subcase_id = f"subcase:{row['source']}:{row['obligation']}:{row['subcase']}"
        if not any(n['id'] == obligation_id for n in nodes):
            nodes.append({'id': obligation_id, 'kind': 'OBLIGATION',
                          'label': row['obligation'], 'state': 'SUPPORTED_GRAMMAR'})
            edges.append({'from': contract, 'to': obligation_id,
                          'relationship': 'SUPPORTED_CONTRACT_GRAMMAR'})
        nodes.append({'id': subcase_id, 'kind': 'REQUIRED_SUBCASE' if row['source'] != 'FINDING'
                      else 'CONFIRMED_FINDING', 'label': row['subcase'], 'state': row['status']})
        edges.append({'from': obligation_id, 'to': subcase_id, 'relationship': 'REQUIRES'})
        observations = []
        for trace_id in row['trace_ids']:
            execution = executions.get(trace_id)
            result = execution.get('result', {}) if execution else {}
            actual = result.get('actual')
            expected = result.get('expected')
            state = ('EVIDENCE_UNAVAILABLE' if execution is None else
                     'MISSING_OBSERVATION' if not isinstance(actual, list) or
                     not isinstance(expected, list) or len(actual) != len(expected) or
                     any(x is None for x in actual) else 'RECORDED')
            observations.append({'trace_id': trace_id, 'state': state,
                                 'observation_count': len(actual) if isinstance(actual, list) else 0})
            node_id = f'trace:{trace_id}'
            if not any(n['id'] == node_id for n in nodes):
                nodes.append({'id': node_id, 'kind': 'EXECUTION_OBSERVATION',
                              'label': trace_id, 'state': state})
            edges.append({'from': subcase_id, 'to': node_id, 'relationship': 'EVIDENCED_BY'})
        for fingerprint in row['finding_fingerprints']:
            if fingerprint in finding_ids:
                node_id = f'finding:{fingerprint}'
                nodes.append({'id': node_id, 'kind': 'REPLAY_CONFIRMED_FINDING',
                              'label': fingerprint, 'state': 'VIOLATED'})
                edges.append({'from': subcase_id, 'to': node_id, 'relationship': 'CONFIRMED_BY'})
        rows.append({**row, 'observations': observations,
                     'evidence_state': ('NOT_APPLICABLE' if row['status'] == 'INAPPLICABLE' else
                         'NOT_EVALUATED' if row['status'] == 'NOT_EVALUATED' else
                         'RECORDED' if row['source'] == 'FINDING' and any(
                             fp in finding_ids for fp in row['finding_fingerprints']) else
                         'EVIDENCE_UNAVAILABLE' if row['source'] == 'FINDING' else
                         'EVIDENCE_UNAVAILABLE' if row['trace_ids'] and not bundle else
                         'MISSING_OBSERVATION' if any(o['state'] != 'RECORDED' for o in observations)
                         else 'RECORDED' if observations else
                         'EVIDENCE_UNAVAILABLE')})
    artifact_id = f"artifact:{(bundle or {}).get('content_hash', 'unavailable')}"
    nodes.append({'id': artifact_id, 'kind': 'EVIDENCE_ARTIFACT',
                  'label': (bundle or {}).get('content_hash'),
                  'state': 'AVAILABLE' if bundle else 'EVIDENCE_UNAVAILABLE'})
    edges.append({'from': contract, 'to': artifact_id, 'relationship': 'RUN_ARTIFACT'})
    edges.append({'from': artifact_id, 'to': f"decision:{run['id']}",
                  'relationship': 'REVIEWED_BY_GATE' if review['gate_decision'] else 'UNKNOWN'})
    return {'schema_version': 1, 'kind': 'ASSURANCE_TRACEABILITY',
            'release_authority': False, 'run_id': run['id'], 'revision': run['revision'],
            'scope_id': run['scope_id'], 'gate_decision': review['gate_decision'],
            'required_denominator': review['required_coverage_denominator'],
            'recorded_observation_rows': sum(row['source'] != 'FINDING' and
                row['evidence_state'] == 'RECORDED' for row in rows),
            'nodes': nodes, 'edges': edges, 'rows': rows,
            'limitation': 'Graph links are exact retained identities or supported grammar links; '
                          'source text alone does not prove every business obligation.'}
