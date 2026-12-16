"""Bounded author-created Phase 9 development comparison; see PHASE9_PROTOCOL.md."""
import argparse
import json
import platform
import random
import time
from pathlib import Path
from backend.app.contracts.models import TransitionContract
from backend.app.experimental.concurrent.synthesis import synthesize_capacity_competition
from backend.app.experimental.concurrent.harness import execute_capacity_history
from backend.app.experimental.concurrent.checker import check_history
from backend.app.experimental.concurrent.replay import replay_capacity_history


def measure(contract_path: Path) -> dict:
    contract = TransitionContract.model_validate_json(contract_path.read_text())
    start = time.perf_counter()
    scenario = synthesize_capacity_competition(contract)
    planning_seconds = time.perf_counter() - start
    if scenario.competing is None:
        raise RuntimeError(scenario.reason)
    schedules = ((False, False), (False, True), (True, False))
    random_choices = []
    for seed in range(3):
        generator = random.Random(seed)
        random_choices.extend(generator.choice(schedules) for _ in range(3))
    methods = {
        'sequential_control': [schedules[0]] * 3,
        'seeded_random': random_choices,
        'bounded_exhaustive': list(schedules) * 3,
        'contract_directed': [schedules[2]] * 3,
    }
    rows = []
    sample_histories = {}
    for candidate in ('correct', 'split_check_write_fault'):
        for name, selections in methods.items():
            row = dict(candidate=candidate, method=name, histories=0, detected=0, conforming=0,
                       unresolved=0, candidate_operations=0, checker_states=0, complete_orders=0,
                       candidate_execution_seconds=0.0, checking_seconds=0.0, replay_seconds=0.0,
                       selected_schedules=[], statuses=[])
            for i, (overlap, reverse) in enumerate(selections):
                start = time.perf_counter()
                history = execute_capacity_history(contract, scenario,
                    mutant=candidate != 'correct', run_id=f'{name}-{candidate}-{i}',
                    overlap=overlap, reverse=reverse)
                row['candidate_execution_seconds'] += time.perf_counter() - start
                start = time.perf_counter()
                result = check_history(contract, history)
                row['checking_seconds'] += time.perf_counter() - start
                if overlap and candidate not in sample_histories:
                    sample_histories[candidate] = {'history':history.model_dump(mode='json'),
                                                   'checker':result.model_dump(mode='json')}
                row['histories'] += 1
                row['candidate_operations'] += len(history.setup) + len(history.operations) + 1
                row['checker_states'] += result.states_explored
                row['complete_orders'] += result.complete_orders_considered
                row['selected_schedules'].append('overlap' if overlap else 'serial-reverse' if reverse else 'serial')
                row['statuses'].append(result.status)
                if result.status == 'NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH':
                    row['detected'] += 1
                    if row['replay_seconds'] == 0:
                        start = time.perf_counter()
                        replay = replay_capacity_history(contract, scenario, history,
                                                         mutant=candidate != 'correct')
                        row['replay_seconds'] = time.perf_counter() - start
                        row['replay_reproduced'] = replay.result_reproduced
                        row['replay_record'] = replay.model_dump(mode='json')
                elif result.status == 'VALID_EXPLANATION_FOUND':
                    row['conforming'] += 1
                else:
                    row['unresolved'] += 1
            rows.append(row)
    return {'schema_version': 1, 'phase': '9-development', 'contract_hash':contract.authority_hash(),
            'environment': {'python':platform.python_version(), 'platform':platform.platform()},
            'planning_seconds':planning_seconds,
            'scenario':{'settled_minor':scenario.settled_minor,'remaining_minor':scenario.remaining_minor,
                        'setup_operations':len(scenario.setup), 'obligation_id':scenario.obligation.obligation_id},
            'rows':rows, 'sample_histories':sample_histories,
            'limitations':'one author-created fault, one numerical contract; not independent or held-out evaluation'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--contract', type=Path, default=Path('examples/approved_contract.json'))
    parser.add_argument('--output', type=Path, default=Path('benchmarks/raw/phase9_concurrent_development.json'))
    args = parser.parse_args()
    result = measure(args.contract)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    for row in result['rows']:
        print(row['candidate'], row['method'], row['detected'], '/', row['histories'],
              'unresolved', row['unresolved'])
