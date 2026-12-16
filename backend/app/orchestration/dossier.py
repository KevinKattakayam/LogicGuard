"""Unsigned advisory dossier composed only from retained, version-bound records."""
from __future__ import annotations


def build_dossier(current_change: dict, run_change: dict, run: dict, review: dict,
                  graph: dict, catalogue: dict, feedback: list[dict], applicability: list[dict],
                  impact: dict, links: list[dict] | None = None,
                  trust_graph: dict | None = None) -> dict:
    if run_change['id'] != run['change_id'] or run_change['revision'] != run['revision']:
        raise ValueError('run and historical revision binding mismatch')
    if current_change['id'] != run_change['id']:
        raise ValueError('current change identity mismatch')
    if catalogue['revision'] != run['revision'] or catalogue['change_id'] != run['change_id']:
        raise ValueError('interpretation catalogue binding mismatch')
    if any(r['change_id'] != run['change_id'] or r['revision'] != run['revision'] for r in feedback):
        raise ValueError('semantic review binding mismatch')
    rows = [{**r, 'catalogue_binding': 'MATCHES_RETAINED_CATALOGUE'
             if r['catalogue_hash'] == catalogue['catalogue_identity'] else 'STALE_CATALOGUE'} for r in feedback]
    links = links or []
    valid_feedback = {row['id'] for row in rows}
    if any(link['change_id'] != run['change_id'] or link['revision'] != run['revision']
           or link['feedback_id'] not in valid_feedback or
           link['catalogue_hash'] != catalogue['catalogue_identity'] or
           link['contract_hash'] != review['approved_contract_hash'] or
           link['approval_event_id'] != review['approval_event_id'] for link in links):
        raise ValueError('intent-contract link binding mismatch')
    selected_applicability = next((item for item in applicability if item['run_id'] == run['id']), None)
    return {'schema_version': 1, 'kind': 'UNSIGNED_POLICY_ASSURANCE_DOSSIER',
            'release_authority': False, 'signed': False, 'run_id': run['id'],
            'change_id': run['change_id'], 'run_revision': run['revision'],
            'current_revision': current_change['revision'], 'run_is_current_revision':
                current_change['revision'] == run['revision'],
            'business_change': run_change['title'],
            'approval_state': run_change['state'],
            'run_started_at': run.get('started_at'), 'run_finished_at': run.get('finished_at'),
            'requirement_source_hashes': [s['content_hash'] for s in run_change['request']['sources']],
            'policy_versions': {'previous': run_change['request']['draft_contract']['old_policy']['version'],
                                'proposed': run_change['request']['draft_contract']['new_policy']['version']},
            'policy_impact': impact['differences'],
            'interpretation_catalogue_identity': catalogue['catalogue_identity'],
            'interpretations': catalogue['interpretations'], 'questions': catalogue['questions'],
            'reference_expectations': catalogue['cases'],
            'outcome_groups': catalogue['outcome_groups'], 'clarification_plan': catalogue['planning'],
            'semantic_reviews': rows,
            'intent_contract_links': links,
            'assurance_trust_graph_summary': ({'node_count': len(trust_graph['nodes']),
                'edge_count': len(trust_graph['edges']), 'review_issue_count': len(trust_graph['issues']),
                'review_issues': trust_graph['issues'], 'release_authority': False}
                if trust_graph is not None else None),
            'reference_disagreement_status': 'NOT_EVALUATED_FOR_THIS_RUN',
            'clarification_to_contract_binding': 'HUMAN_CONFIRMED_ASSOCIATION' if any(
                link['relation'] == 'CONFIRM' and link['contract_hash'] == review['approved_contract_hash']
                for link in links) else 'NOT_ESTABLISHED',
            'clarification_to_contract_reason':
                'An authenticated operator may explicitly associate matching clarification feedback with an approved clause. This advisory association is not independent semantic approval or release authority.',
            'unresolved_human_feedback': [r['id'] for r in rows if r['stance'] != 'AGREE'
                                          or r['catalogue_binding'] != 'MATCHES_RETAINED_CATALOGUE'],
            'approved_contract_hash': review['approved_contract_hash'],
            'approval_binding_matches': review['approval_binding_matches'],
            'approval_event_id': review['approval_event_id'],
            'gate_decision': review['gate_decision'], 'gate_reason_codes': review['gate_reason_codes'],
            'scope_id': review['scope_id'], 'lifecycle': review['lifecycle'],
            'coverage': review['coverage'], 'required_coverage_denominator': review['required_coverage_denominator'],
            'confirmed_findings': review['confirmed_findings'], 'gaps': review['gaps'],
            'observation_links': [{'obligation': r['obligation'], 'subcase': r['subcase'],
                                   'evidence_state': r['evidence_state'],
                                   'trace_ids': r['trace_ids'], 'finding_fingerprints': r['finding_fingerprints']}
                                  for r in graph['rows']],
            'evidence_applicability': selected_applicability,
            'other_revision_evidence': [r for r in applicability if r['run_id'] != run['id']],
            'candidate_manifest_hash': review['candidate_manifest_hash'],
            'has_signed_attestation': review['has_signed_attestation'],
            'has_evidence_bundle': review['has_evidence_bundle'],
            'limitations': [
                'This dossier is an unsigned advisory projection, not a signed assurance artifact.',
                'Reference expectations are synthetic; human feedback is not contract approval.',
                'Prior-revision evidence is not reused by the authoritative gate.',
                'Only the existing scoped gate determines PASS, HOLD or BLOCK.']}
