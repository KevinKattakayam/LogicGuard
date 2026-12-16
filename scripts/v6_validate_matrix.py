"""Run the frozen author-created V6 engineering matrix; no target execution."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import tracemalloc

from backend.app.orchestration.subscription_experiment import compare_membership_policies

ROOT = Path(__file__).resolve().parents[1]


def evaluate() -> dict:
    protocol_path = ROOT / 'benchmarks/V6_CROSS_DOMAIN_PROTOCOL.json'
    protocol_raw = protocol_path.read_bytes()
    protocol_hash = hashlib.sha256(protocol_raw).hexdigest()
    expected_hash = (ROOT / 'benchmarks/V6_CROSS_DOMAIN_PROTOCOL.sha256').read_text().split()[0]
    if protocol_hash != expected_hash:
        raise ValueError('frozen V6 protocol hash mismatch')
    protocol = json.loads(protocol_raw)
    if protocol['status'] != 'FROZEN_BEFORE_V6_IMPLEMENTATION_AND_EXECUTION':
        raise ValueError('unsupported V6 protocol')
    tracemalloc.start()
    start = time.perf_counter_ns()
    first, replay = compare_membership_policies(), compare_membership_policies()
    replay_agrees = json.dumps(first, sort_keys=True) == json.dumps(replay, sort_keys=True)
    rows = {row['case_id']: row for row in first['cases']}
    results = []
    for expected in protocol['cases']:
        if expected['id'] == 'IDENTICAL_POLICIES':
            same = compare_membership_policies(2, 2)
            case = next(x for x in same['cases'] if x['case_id'] == 'EXISTING_OUTSIDE_NEW_GRACE')
            actual = {'previous':case['previous']['final']['decision'],
                      'proposed':case['proposed']['final']['decision'],
                      'classification':'PRESERVED' if all(not x['outcome_changed'] for x in same['cases']) else 'UNRESOLVED'}
        elif expected['id'] == 'MISSING_INTERPRETATION':
            try:
                compare_membership_policies(7, 2, '')
                actual = {'previous':'NOT_EXECUTED','proposed':'NOT_EXECUTED','classification':'INVALIDLY_ACCEPTED'}
            except ValueError:
                actual = {'previous':'NOT_EXECUTED','proposed':'NOT_EXECUTED','classification':'INPUT_REJECTED'}
        else:
            case = rows[expected['id']]
            actual = {'previous':case['previous']['final']['decision'],
                      'proposed':case['proposed']['final']['decision'],
                      'classification':case['classification']}
        agreement = all(actual[k] == expected[k] for k in ('previous','proposed','classification'))
        results.append({'case_id':expected['id'], 'expected':{k:expected[k] for k in ('previous','proposed','classification')},
                        'actual':actual, 'agreement':agreement})
    runtime_ms = round((time.perf_counter_ns() - start) / 1_000_000, 3)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    source = ROOT / 'backend/app/orchestration/subscription_experiment.py'
    return {'schema_version':1,'scope':'AUTHOR_CREATED_SYNTHETIC_ENGINEERING_STUDY',
            'release_authority':False,'candidate_executed':False,
            'protocol_sha256':protocol_hash,'implementation_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
            'case_count':len(results),'classification_agreement_count':sum(x['agreement'] for x in results),
            'fresh_replay_agreement':replay_agrees,'reference_operation_count':first['reference_operation_count'],
            'runtime_ms':runtime_ms,'peak_traced_python_bytes':peak,'rows':results,
            'limitation':'Same-author expected labels; deterministic reference-only runs do not validate the business semantics or a candidate.'}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = evaluate()
    with args.output.open('x', encoding='utf-8') as out:
        json.dump(result, out, indent=2, sort_keys=True)
        out.write('\n')
    print(json.dumps({k:result[k] for k in ('case_count','classification_agreement_count','fresh_replay_agreement','reference_operation_count','runtime_ms','peak_traced_python_bytes')},sort_keys=True))
    return 0 if result['classification_agreement_count'] == result['case_count'] and result['fresh_replay_agreement'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
