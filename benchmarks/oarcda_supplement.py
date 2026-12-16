"""Read-only response and specification ablations from retained synthetic evidence."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

from backend.app.experimental.cross_domain.models import InventoryOperation
from backend.app.experimental.incremental_assurance.outcome_property import check_outcomes

ROOT = Path(__file__).resolve().parents[1]


def evaluate() -> dict:
    negative_path = ROOT / 'benchmarks/raw/v2c_terminal_negative_exploratory.json'
    mutation_path = ROOT / 'benchmarks/raw/v2c_spec_discrimination.json'
    negative_raw = negative_path.read_bytes()
    mutation_raw = mutation_path.read_bytes()
    negative = json.loads(negative_raw)
    mutation = json.loads(mutation_raw)
    if negative.get('schema_version') != 1 or not negative.get('replay_confirmed') or negative.get('replay_attempts') != 2:
        raise ValueError('terminal negative evidence or replay incomplete')
    if mutation.get('schema_version') != 1 or mutation.get('scope') != 'UNSIGNED_V2C_SPEC_DISCRIMINATION':
        raise ValueError('unsupported mutation discrimination evidence')
    case = negative['original']
    operations = tuple(InventoryOperation.model_validate(x) for x in case['operations'])
    worlds = case['worlds']
    if any(len(worlds[name]) != len(operations) for name in ('previous_reference','previous_target','updated_reference','updated_target')):
        raise ValueError('unpaired terminal observations')
    def final_state(name):
        last = worlds[name][-1]
        return (last['reservations'], last['stock'], last['shipments'])
    strict = check_outcomes(operations, tuple(worlds['updated_target']), 'STRICT_REJECTION')
    alternative = check_outcomes(operations, tuple(worlds['updated_target']), 'IDEMPOTENT_SUCCESS')
    if strict.status != 'VIOLATED' or alternative.status != 'SATISFIED':
        raise ValueError('unexpected response semantic assessment')
    by_method = {}
    for method in sorted({row['method'] for row in mutation['rows']}):
        rows = [row for row in mutation['rows'] if row['method'] == method and row['history_budget'] == 3]
        by_method[method] = {'seed_runs': len(rows),
            'distinguished': sum(row['status'] == 'OBSERVABLY_DISTINGUISHED' for row in rows),
            'unresolved_within_budget': sum(row['status'] == 'NOT_DISTINGUISHED_WITHIN_BUDGET' for row in rows),
            'reference_operations': sum(row.get('reference_operations', 0) for row in rows),
            'information_condition': sorted({row['information_condition'] for row in rows})}
    return {'schema_version': 1, 'scope': 'UNSIGNED_SYNTHETIC_SUPPLEMENT',
        'sources_sha256': {str(negative_path.relative_to(ROOT)): sha256(negative_raw).hexdigest(),
                           str(mutation_path.relative_to(ROOT)): sha256(mutation_raw).hexdigest()},
        'response_ablation': {'history_length': len(operations),
            'updated_reference_target_full_agreement': worlds['updated_reference'] == worlds['updated_target'],
            'all_final_states_equal_without_response': len({json.dumps(final_state(name), sort_keys=True) for name in worlds}) == 1,
            'old_final_response': {key: worlds['previous_target'][-1][key] for key in ('accepted','reason')},
            'updated_final_response': {key: worlds['updated_target'][-1][key] for key in ('accepted','reason')},
            'property_v2_updated_target': case['properties']['updated_target'],
            'strict_v3': asdict(strict), 'idempotent_alternative_v3': asdict(alternative),
            'fresh_replay_attempts': negative['replay_attempts'],
            'fresh_replay_confirmed': negative['replay_confirmed'],
            'interpretation': 'A state-only observer misses a response-only difference; whether it is a violation depends on the explicitly selected response rule.'},
        'specification_mutation_budget_3': by_method,
        'limitations': ['Retrospective read-only assessment of separately retained author-created evidence.',
                        'Mutation-assisted selection sees clause identity and is not equal-information.',
                        'Discrimination within a finite pool does not prove specification correctness.']}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError('refusing to replace retained evidence')
    result = evaluate()
    args.output.write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    print(json.dumps({'output': str(args.output), 'response': result['response_ablation'],
                      'mutation_budget_3': result['specification_mutation_budget_3']}, sort_keys=True))


if __name__ == '__main__':
    main()
