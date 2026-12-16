"""Bounded advisory identity links over retained refund assurance records."""
from __future__ import annotations


def build_trust_graph(change: dict, current: dict, run: dict, review: dict,
                      trace: dict, catalogue: dict, feedback: list[dict],
                      links: list[dict], bundle: dict | None) -> dict:
    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    issues: list[dict] = []

    def node(identity: str, kind: str, state: str, source: str, label: str | None = None):
        nodes[identity] = {'id': identity, 'kind': kind, 'state': state,
                           'source_record': source, 'label': label}

    def edge(left: str, right: str, relation: str, state: str, source: str, reason: str):
        edges.append({'from': left, 'to': right, 'relationship': relation,
                      'state': state, 'source_record': source, 'reason': reason})

    def issue(code: str, source: str, reason: str):
        issues.append({'code': code, 'source_record': source, 'reason': reason})

    revision = f"revision:{change['id']}:{run['revision']}"
    run_id = f"run:{run['id']}"
    node(revision, 'POLICY_REVISION', 'HISTORICAL' if current['revision'] != run['revision'] else 'CURRENT',
         f"change:{change['id']}:r{run['revision']}", change['title'])
    for source in change['request']['sources']:
        identity = f"requirement:{source['content_hash']}"
        node(identity, 'BUSINESS_REQUIREMENT', 'RECORDED', f"source:{source['source_id']}", source['source_id'])
        edge(identity, revision, 'BELONGS_TO_REVISION', 'ESTABLISHED',
             f"change:{change['id']}:r{run['revision']}", 'The retained revision contains this exact source hash.')

    catalogue_id = f"catalogue:{catalogue['catalogue_identity']}"
    if catalogue.get('change_id') == change['id'] and catalogue.get('revision') == run['revision']:
        node(catalogue_id, 'INTERPRETATION_CATALOGUE', 'REFERENCE_ONLY', catalogue_id)
        edge(revision, catalogue_id, 'HAS_SUPPORTED_CATALOGUE', 'ESTABLISHED', catalogue_id,
             'The finite catalogue is bound to this change and revision.')
    else:
        issue('CATALOGUE_BINDING_MISMATCH', catalogue_id, 'Catalogue change or revision identity differs.')

    interpretation_ids = set()
    for interpretation in catalogue.get('interpretations', []):
        identity = f"interpretation:{catalogue['catalogue_identity']}:{interpretation['id']}"
        interpretation_ids.add(interpretation['id'])
        node(identity, 'INTERPRETATION', 'PROPOSED', catalogue_id, interpretation['id'])
        edge(catalogue_id, identity, 'PROPOSES', 'ESTABLISHED', catalogue_id,
             'This interpretation is declared in the bounded catalogue.')
    questions = {item['id']: item for item in catalogue.get('questions', [])}
    for question in questions.values():
        identity = f"question:{catalogue['catalogue_identity']}:{question['id']}"
        node(identity, 'CLARIFICATION_QUESTION', 'ADVISORY', catalogue_id, question['id'])
        edge(catalogue_id, identity, 'DECLARES_QUESTION', 'ESTABLISHED', catalogue_id,
             'The catalogue declares this finite question and its supported answers.')
    for case in catalogue.get('cases', []):
        for interpretation_id, outcome in case.get('outcomes', {}).items():
            if interpretation_id not in interpretation_ids:
                issue('UNKNOWN_REFERENCE_INTERPRETATION', catalogue_id,
                      f"Case {case['case_id']} names an interpretation absent from the catalogue.")
                continue
            identity = f"expectation:{catalogue['catalogue_identity']}:{case['case_id']}:{interpretation_id}"
            state = 'MISSING_OBSERVATION' if outcome is None else 'REFERENCE_ONLY'
            node(identity, 'REFERENCE_EXPECTATION', state, catalogue_id, case['case_id'])
            edge(f"interpretation:{catalogue['catalogue_identity']}:{interpretation_id}", identity,
                 'EVALUATED_ON_SYNTHETIC_CASE', state, catalogue_id,
                 'Reference expectation for a fixed synthetic history; no candidate executed.')

    feedback_by_id = {item['id']: item for item in feedback}
    for item in feedback:
        identity = f"feedback:{item['id']}"
        bound = item['change_id'] == change['id'] and item['revision'] == run['revision'] and item['catalogue_hash'] == catalogue['catalogue_identity']
        node(identity, 'HUMAN_FEEDBACK', 'RECORDED' if bound else 'CONFLICTING', f"semantic_review:{item['id']}", item['stance'])
        question = questions.get(item['question_id'])
        if not bound or item['interpretation_id'] not in interpretation_ids or question is None or question['answers'].get(item['interpretation_id']) != item['answer']:
            issue('FEEDBACK_BINDING_MISMATCH', f"semantic_review:{item['id']}",
                  'Revision, catalogue, interpretation, question or declared answer does not match.')
            continue
        edge(f"interpretation:{catalogue['catalogue_identity']}:{item['interpretation_id']}", identity,
             'REVIEWED_AS', 'ESTABLISHED', f"semantic_review:{item['id']}",
             'An authenticated local principal recorded this advisory response.')
        edge(f"question:{catalogue['catalogue_identity']}:{item['question_id']}", identity,
             'ANSWERED_BY', 'ESTABLISHED', f"semantic_review:{item['id']}",
             'The stored answer matches this catalogue question.')

    approval = change.get('approval')
    contract_hash = approval['contract_hash'] if approval else None
    contract_id = f"contract:{contract_hash}" if contract_hash else f"contract:unapproved:{change['id']}:{run['revision']}"
    node(contract_id, 'APPROVED_CONTRACT', 'BOUND' if review['approval_binding_matches'] else 'UNESTABLISHED',
         f"change:{change['id']}:r{run['revision']}", contract_hash)
    if review['approval_binding_matches']:
        edge(revision, contract_id, 'APPROVED_AS', 'ESTABLISHED',
             f"approval:{approval['approval_event_id']}", 'Approval and run contract hashes match this exact revision.')
    else:
        issue('APPROVAL_BINDING_UNESTABLISHED', f"change:{change['id']}:r{run['revision']}",
              'No matching approved contract identity is available for the retained run.')

    confirmed_feedback = set()
    for link in links:
        source = f"intent_contract_link:{link['id']}"
        identity = f"association:{link['id']}"
        item = feedback_by_id.get(link['feedback_id'])
        clause = next((row for row in (change.get('contract') or {}).get('clauses', [])
                       if item and row['subject'] == item['question_id']), None)
        valid = bool(item and approval and link['change_id'] == change['id'] and
                     link['revision'] == run['revision'] and link['catalogue_hash'] == catalogue['catalogue_identity'] and
                     link['contract_hash'] == contract_hash and link['approval_event_id'] == approval['approval_event_id'] and
                     link['interpretation_id'] == item['interpretation_id'] and link['question_id'] == item['question_id'] and
                     link['answer'] == item['answer'] and clause and
                     (link['relation'] == 'CONFIRM') == (clause['rule'] == item['answer']) and
                     (link['relation'] != 'CONFIRM' or item['stance'] == 'AGREE'))
        node(identity, 'CLAUSE_ASSOCIATION', 'CONFLICTING' if not valid else
             'HISTORICAL' if current['revision'] != run['revision'] else link['relation'], source, link['relation'])
        if not valid:
            issue('ASSOCIATION_BINDING_MISMATCH', source,
                  'Feedback, catalogue, approval or approved clause does not support this association.')
            continue
        edge(f"feedback:{item['id']}", identity, 'EXPLICITLY_ASSOCIATED', 'ESTABLISHED', source,
             'The authenticated local operator explicitly recorded this advisory relationship.')
        edge(identity, contract_id, 'REFERS_TO_APPROVED_CLAUSE',
             'HISTORICAL' if current['revision'] != run['revision'] else link['relation'], source,
             'The relation was checked against the stored approved clause and approval event.')
        if link['relation'] == 'CONFIRM':
            confirmed_feedback.add(item['id'])
    for item in feedback:
        if item['id'] not in confirmed_feedback:
            issue('CLAUSE_ASSOCIATION_UNESTABLISHED', f"semantic_review:{item['id']}",
                  'This feedback has no valid explicit confirmation to the approved clause.')

    node(run_id, 'VERIFICATION_RUN', run['state'], run_id)
    if review['approval_binding_matches']:
        edge(contract_id, run_id, 'VERIFIED_UNDER', 'ESTABLISHED', run_id,
             'The retained run report matches the approved contract hash and revision.')
    decision_id = f"decision:{run['id']}"
    node(decision_id, 'STORED_RELEASE_VERDICT', review['gate_decision'] or 'NOT_EVALUATED', run_id,
         review['gate_decision'])
    if review['gate_decision'] is not None:
        edge(run_id, decision_id, 'STORED_GATE_RESULT', 'ESTABLISHED', run_id,
             'Copied from the existing completed scoped gate; this graph calculates no verdict.')
    else:
        issue('GATE_RESULT_UNAVAILABLE', run_id, 'No completed gate result is retained.')
    for row in trace['rows']:
        identity = f"subcase:{row['source']}:{row['obligation']}:{row['subcase']}"
        node(identity, 'DECLARED_SUBCASE' if row['source'] != 'FINDING' else 'FINDING',
             row['status'], run_id, row['obligation'])
        edge(run_id, identity, 'REPORTS_SUBCASE', 'ESTABLISHED', run_id,
             'The retained coverage or confirmed-finding row records this subcase.')
        if row['evidence_state'] not in ('RECORDED', 'NOT_APPLICABLE'):
            issue('SUBCASE_EVIDENCE_INCOMPLETE', run_id,
                  f"{row['obligation']}/{row['subcase']}: {row['evidence_state']}.")
        for observation in row['observations']:
            observation_id = f"observation:{observation['trace_id']}"
            node(observation_id, 'RETAINED_OBSERVATION', observation['state'],
                 f"bundle:{run['id']}:{observation['trace_id']}", observation['trace_id'])
            edge(identity, observation_id, 'HAS_RECORDED_TRACE', observation['state'],
                 f"bundle:{run['id']}:{observation['trace_id']}",
                 'The coverage row names this trace; completeness is separately classified.')
    artifact_id = f"artifact:{run['id']}"
    node(artifact_id, 'EVIDENCE_ARTIFACT', 'AVAILABLE' if bundle else 'UNAVAILABLE', run_id)
    if bundle:
        edge(run_id, artifact_id, 'RETAINED_BUNDLE', 'ESTABLISHED', run_id,
             'The server retains this validated run evidence bundle.')
    else:
        issue('EVIDENCE_ARTIFACT_UNAVAILABLE', run_id, 'No local evidence bundle is retained for this run.')
    for finding in (bundle or {}).get('findings', []):
        fingerprint = finding.get('discrepancy', {}).get('fingerprint')
        if not fingerprint:
            continue
        identity = f"finding:{fingerprint}"
        state = finding.get('reproduction_status', 'UNKNOWN')
        node(identity, 'VERIFICATION_FINDING', state, artifact_id, fingerprint)
        edge(run_id, identity, 'RECORDED_FINDING', 'ESTABLISHED', artifact_id,
             'The retained bundle contains this finding and its replay status.')
    return {'schema_version': 1, 'kind': 'ADVISORY_ASSURANCE_TRUST_GRAPH',
            'release_authority': False, 'run_id': run['id'], 'change_id': change['id'],
            'revision': run['revision'], 'current_revision': current['revision'],
            'scope_id': run['scope_id'], 'stored_gate_decision': review['gate_decision'],
            'nodes': sorted(nodes.values(), key=lambda item: item['id']),
            'edges': sorted(edges, key=lambda item: (item['from'], item['to'], item['relationship'])),
            'issues': sorted(issues, key=lambda item: (item['code'], item['source_record'], item['reason'])),
            'limitation': 'Advisory identity projection only. It neither proves business semantics nor changes the scoped gate.'}
