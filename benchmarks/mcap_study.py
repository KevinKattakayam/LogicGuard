"""Bounded author-created MCAP engineering study; no target execution."""
from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
import tracemalloc

from backend.app.intent.mcap import analyze_catalogue, refund_catalogue, subscription_catalogue

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / 'benchmarks/MCAP_PROTOCOL_V1.json'
AMENDMENT = ROOT / 'benchmarks/MCAP_PROTOCOL_AMENDMENT_V1.json'


def w(name, outcome): return {'id': name, 'outcomes': {'case': outcome}}
def q(name, answers): return {'id': name, 'answers': answers}


def fixtures():
    a, b, c, d = w('a', 'ALLOW'), w('b', 'DENY'), w('c', 'HOLD'), w('d', 'REVIEW')
    return {
        'one_question': ([a,b], [q('q', {'a':'A','b':'B'})], 255),
        'two_questions': ([a,b,c], [q('left', {'a':'A','b':'B','c':'B'}), q('right', {'a':'A','b':'A','c':'C'})], 255),
        'tied_minima': ([a,b], [q('q2', {'a':'A','b':'B'}), q('q1', {'a':'A','b':'B'})], 255),
        'stable': ([a,w('b','ALLOW')], [], 255),
        'irrelevant': ([a,b], [q('noise', {'a':'same','b':'same'}), q('signal', {'a':'A','b':'B'})], 255),
        'missing_observation': ([a,w('b',None)], [q('q', {'a':'A','b':'B'})], 255),
        'unanswerable': ([a,b], [q('q', {'a':'same','b':'same'})], 255),
        'budget': ([a,b], [q('q', {'a':'A','b':'B'})], 1),
        'unsupported': ([a,w('b','UNSUPPORTED')], [q('q', {'a':'A','b':'B'})], 255),
    }


def run() -> dict:
    protocol_bytes = PROTOCOL.read_bytes()
    digest = sha256(protocol_bytes).hexdigest()
    expected_digest = (ROOT / 'benchmarks/MCAP_PROTOCOL_V1.sha256').read_text().split()[0]
    if digest != expected_digest:
        raise ValueError('frozen protocol hash mismatch')
    protocol = json.loads(protocol_bytes)
    amendment_bytes = AMENDMENT.read_bytes()
    amendment = json.loads(amendment_bytes)
    if amendment['original_protocol_sha256'] != digest:
        raise ValueError('protocol amendment binding mismatch')
    controls = {case['id']: case for case in protocol['synthetic_controls']}
    if set(controls) != set(fixtures()):
        raise ValueError('case register differs from frozen protocol')
    contract = json.loads((ROOT / 'examples/approved_contract.json').read_text())
    contract['approval'] = {'status': 'DRAFT'}
    change = {'id':'authored-refund','revision':1,'state':'DRAFT',
              'request':{'draft_contract':contract,'sources':[]}}
    results = {}
    tracemalloc.start()
    started = perf_counter_ns()
    for name,(worlds,questions,budget) in fixtures().items():
        output = analyze_catalogue(worlds, ['case'], questions, budget)
        observed = {'status':output['planning']['status'],
                    'case_classification':output['cases'][0]['classification'],
                    'minimum_question_ids':output['planning']['minimum_question_ids'],
                    'tied_minimum_set_count':output['planning']['tied_minimum_set_count'],
                    'baselines':output['planning']['baselines'],
                    'unresolved_pair_count':len(output['planning']['unresolved_pairs']),
                    'subsets_examined':output['planning']['subsets_examined']}
        expected = controls[name]
        agreement = (observed['status'] == expected.get('expected_status',observed['status']) and
                     observed['case_classification'] == expected.get('expected_case_classification',observed['case_classification']) and
                     (expected.get('expected_minimum_questions') is None or
                      len(observed['minimum_question_ids'] or []) == expected['expected_minimum_questions']) and
                     (expected.get('expected_tied_minimum_sets') is None or
                      observed['tied_minimum_set_count'] == expected['expected_tied_minimum_sets']))
        results[name] = {**observed,'agrees_with_authored_register':agreement}
    refund = refund_catalogue(change)
    subscription = subscription_catalogue(7,2)
    reference_histories = 4 * 2 + 2 * 1
    reference_operations = 4 * (3 + 4) + 2 * 3
    if (reference_histories > amendment['amended_maximum_reference_histories'] or
            reference_operations > amendment['amended_maximum_reference_business_operations']):
        raise ValueError('amended reference execution budget exceeded')
    elapsed_ms = (perf_counter_ns()-started)/1_000_000
    _,peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    first = {'controls':results,
             'refund':{'planning':refund['planning'],'case_classifications':[x['classification'] for x in refund['cases']],
                       'catalogue_identity':refund['catalogue_identity']},
             'subscription':{'planning':subscription['planning'],'case_classifications':[x['classification'] for x in subscription['cases']],
                             'catalogue_identity':subscription['catalogue_identity']}}
    second = {'controls':{name:analyze_catalogue(worlds,['case'],questions,budget)['planning']['status']
                          for name,(worlds,questions,budget) in fixtures().items()},
              'refund':refund_catalogue(change)['catalogue_identity'],
              'subscription':subscription_catalogue(7,2)['catalogue_identity']}
    repeat_agreement = (all(first['controls'][name]['status']==second['controls'][name] for name in results) and
                        refund['catalogue_identity']==second['refund'] and
                        subscription['catalogue_identity']==second['subscription'])
    return {'schema_version':1,'study_id':protocol['study_id'],'protocol_sha256':digest,
            'protocol_amendment_sha256':sha256(amendment_bytes).hexdigest(),
            'reference_history_executions':reference_histories,
            'reference_business_operations':reference_operations,
            'implementation_sha256':sha256((ROOT/'backend/app/intent/mcap.py').read_bytes()).hexdigest(),
            'release_authority':False,'candidate_executed':False,'signed_evidence':False,
            'control_count':len(results),'authored_register_agreement_count':sum(x['agrees_with_authored_register'] for x in results.values()),
            'repeat_agreement':repeat_agreement,'elapsed_milliseconds':elapsed_ms,
            'peak_traced_python_bytes':peak_bytes,**first,
            'limitations':protocol['limitations']}


if __name__ == '__main__':
    print(json.dumps(run(),sort_keys=True,indent=2))
