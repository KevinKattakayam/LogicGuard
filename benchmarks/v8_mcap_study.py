"""Run the frozen, abstract V8 MCAP controls. No business or target execution."""
import hashlib
import json
from pathlib import Path
import time
import tracemalloc

from backend.app.intent.mcap import analyze_catalogue

ROOT = Path(__file__).resolve().parent
PROTOCOL = ROOT / 'v8_mcap_protocol.json'


def run_study():
    expected_hash = (ROOT / 'v8_mcap_protocol.sha256').read_text().split()[0]
    raw = PROTOCOL.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_hash:
        raise ValueError('frozen V8 protocol digest mismatch')
    protocol = json.loads(raw)
    rows = []
    for case in protocol['cases']:
        worlds, questions = case['worlds'], case['questions']
        names = list(worlds[0]['outcomes'])
        limit = case.get('max_subsets', protocol['limits']['default_max_subsets'])
        tracemalloc.start()
        start = time.perf_counter_ns()
        first = analyze_catalogue(worlds, names, questions, limit)
        elapsed_ns = time.perf_counter_ns() - start
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        second = analyze_catalogue(worlds, names, questions, limit)
        if first != second:
            raise AssertionError('non-deterministic semantic result')
        planning = first['planning']
        exact = planning['minimum_question_ids']
        if planning['status'] != case['expected_status'] or (len(exact) if exact is not None else None) != case['expected_exact_count']:
            raise AssertionError(f"preregistered expectation mismatch: {case['id']}")
        rows.append({'case_id': case['id'], 'status': planning['status'],
                     'exact_selected': exact, 'exact_count': len(exact) if exact is not None else None,
                     'tied_minimum_set_count': planning['tied_minimum_set_count'],
                     'unresolved_pair_count': len(planning['unresolved_pairs']),
                     'subsets_examined': planning['subsets_examined'],
                     'baseline_selected': planning['baselines'],
                     'elapsed_ns': elapsed_ns, 'peak_python_allocated_bytes': peak_bytes,
                     'reproducible': True})
    return {'schema_version': 1, 'kind': 'AUTHOR_CONTROLLED_ABSTRACT_MCAP_RESULT',
            'protocol_sha256': expected_hash, 'case_count': len(rows),
            'accepted_control_count': len(rows), 'rows': rows,
            'limitation': 'Abstract authored partitions; timings and traced allocations are single local measurements. No business semantics, independent review or general performance claim.'}


if __name__ == '__main__':
    print(json.dumps(run_study(), sort_keys=True, indent=2))
