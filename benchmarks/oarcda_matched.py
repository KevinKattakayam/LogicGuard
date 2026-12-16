"""Bounded, unsigned comparison over the frozen V2-C synthetic case register.

Selection and semantic-oracle effectiveness are reported separately. The
Hypothesis state machine schedules the same finite history pool; it does not
claim to generate arbitrary business histories.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
import resource

from hypothesis import Phase, seed, settings, strategies as st
from hypothesis.stateful import RuleBasedStateMachine, rule, get_state_machine_test

from backend.app.experimental.contract_delta.runner import run_case, verify_evidence
from backend.app.experimental.contract_delta.witnesses import refund_contract_pair, inventory_contract_pair
from scripts.v2c_contract_delta_experiment import run as run_v2c

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / 'benchmarks/OARCDA_MATCHED_PROTOCOL.json'


def read_protocol() -> tuple[dict, str]:
    raw = PROTOCOL.read_bytes()
    digest = sha256(raw).hexdigest()
    if digest != (PROTOCOL.with_suffix('.sha256')).read_text().split()[0]:
        raise ValueError('matched protocol digest mismatch')
    protocol = json.loads(raw)
    if protocol.get('schema_version') != 1 or protocol.get('scope') != 'UNSIGNED_SYNTHETIC_RESEARCH_ONLY':
        raise ValueError('unsupported matched protocol')
    for relative, expected in protocol['source_artifacts_sha256'].items():
        if sha256((ROOT / relative).read_bytes()).hexdigest() != expected:
            raise ValueError('source identity mismatch: ' + relative)
    return protocol, digest


def hypothesis_pool_order(size: int, chosen_seed: int) -> list[int]:
    """A seeded stateful schedule, with unique visits and no hidden fault input."""
    if not 1 <= size <= 12:
        raise ValueError('unsupported history pool size')
    completed: list[list[int]] = []

    class PoolMachine(RuleBasedStateMachine):
        def __init__(self):
            super().__init__()
            self.order: list[int] = []

        @rule(choice=st.integers(min_value=0, max_value=size - 1))
        def choose_history(self, choice: int):
            # A draw addresses the remaining pool; duplicates advance to the
            # next unvisited slot so one history never gets a free retry.
            for offset in range(size):
                candidate = (choice + offset) % size
                if candidate not in self.order:
                    self.order.append(candidate)
                    break

        def teardown(self):
            completed.append(self.order[:])

    generated_test = get_state_machine_test(PoolMachine, settings=settings(
        max_examples=8, stateful_step_count=size, database=None,
        phases=(Phase.generate,), deadline=None))
    seed(chosen_seed)(generated_test)()
    # The first Hypothesis example is deliberately simple. Use the final
    # generated example, chosen without observing a target result.
    if len(completed) != 8 or len(completed[-1]) != size or set(completed[-1]) != set(range(size)):
        raise ValueError('Hypothesis did not produce a complete unique pool order')
    return completed[-1]


def oracle_decision(row: dict, method: str) -> tuple[str, str]:
    mismatch = bool(row['updated_discrepancy_indices'])
    old_mismatch = bool(row['previous_discrepancy_indices'])
    target_property = row['properties_v2']['updated_target']
    reference_property = row['properties_v2']['updated_reference']
    target_bad = bool(target_property['violations'])
    reference_bad = bool(reference_property['violations'])
    if method == 'reference_comparison':
        return ('DEFECT' if mismatch else 'NO_DEFECT', 'UPDATED_REFERENCE_TARGET_DIFFERENCE' if mismatch else 'UPDATED_AGREEMENT')
    if method == 'independent_properties':
        if target_property['status'] == 'UNRESOLVED':
            return 'UNRESOLVED', 'PROPERTY_OBSERVATION_GAP'
        return ('DEFECT' if target_bad else 'NO_DEFECT', 'PROPERTY_VIOLATION' if target_bad else 'PROPERTY_SATISFIED')
    if method == 'comparison_plus_properties':
        if mismatch or target_bad:
            return 'DEFECT', 'DIFFERENCE_OR_PROPERTY_VIOLATION'
        return ('UNRESOLVED', 'PROPERTY_OBSERVATION_GAP') if target_property['status'] == 'UNRESOLVED' else ('NO_DEFECT', 'AGREEMENT_AND_PROPERTY_SATISFIED')
    if method == 'relational_without_audit':
        if mismatch:
            if old_mismatch:
                return 'DEFECT', 'PERSISTING_DIFFERENCE'
            if row['reference_change_indices'] != row['target_change_indices']:
                return 'DEFECT', 'CHANGE_MISMATCH'
            return 'DEFECT', 'UPDATED_DIFFERENCE'
        if old_mismatch:
            return 'NO_DEFECT', 'PRIOR_DIFFERENCE_RESOLVED'
        if row['reference_change_indices']:
            return 'NO_DEFECT', 'ALIGNED_VERSION_CHANGE'
        return 'NO_DEFECT', 'FOUR_WORLD_AGREEMENT'
    if method != 'oracle_audited_relational':
        raise ValueError('unsupported oracle ablation')
    if target_property['status'] == 'UNRESOLVED' or reference_property['status'] == 'UNRESOLVED':
        return 'UNRESOLVED', 'PROPERTY_OBSERVATION_GAP'
    # Without the direct raw final state itself, a PAID row with no ledger
    # cannot distinguish an observation failure from a real ledger defect.
    final = row['worlds']['updated_target'][-1]
    if row['domain'] == 'refund' and any(r['status'] == 'PAID' for r in final['records']) and not final['ledger']:
        return 'UNRESOLVED', 'PAID_LEDGER_EVIDENCE_CONFLICT'
    if reference_bad and not target_bad:
        return 'UNRESOLVED', 'REFERENCE_PROPERTY_DISAGREEMENT'
    if target_bad:
        return 'DEFECT', 'INDEPENDENT_PROPERTY_VIOLATION'
    if mismatch:
        return 'DEFECT', 'UPDATED_REFERENCE_TARGET_DIFFERENCE'
    if list(row['findings']) == ['CHANGE_COVERAGE_GAP']:
        return 'UNRESOLVED', 'CHANGE_NOT_EXERCISED'
    return 'NO_DEFECT', 'NO_TARGET_VIOLATION_OBSERVED'


def score(rows: list[dict], method: str) -> dict:
    counts = Counter()
    for row in rows:
        key = ('positive' if row['target_fault'] else 'negative', row['decisions'][method]['decision'])
        counts[key] += 1
    return {'true_positives': counts['positive', 'DEFECT'],
            'false_negatives': counts['positive', 'NO_DEFECT'],
            'positive_unresolved': counts['positive', 'UNRESOLVED'],
            'true_negatives': counts['negative', 'NO_DEFECT'],
            'false_positives': counts['negative', 'DEFECT'],
            'negative_unresolved': counts['negative', 'UNRESOLVED']}


def compare(protocol: dict, primary: dict) -> dict:
    cases = primary['cases']
    expected_pairs = {(case_id, configuration) for case_id in protocol['case_ids']
                      for configuration in protocol['configurations']
                      if case_id.split('_', 1)[0] == configuration.split('_', 1)[0]}
    if {(row['case_id'], row['configuration']) for row in cases} != expected_pairs or len(cases) != 40:
        raise ValueError('incomplete or duplicate frozen case register')
    if not all(verify_evidence(row) for row in cases) or len(primary['replays']) != 40 or not all(x['confirmed'] and x['attempts'] == 2 for x in primary['replays']):
        raise ValueError('primary evidence or replay incomplete')
    by_case = {case['id']: case for case in json.loads((ROOT / 'docs/V2C_FROZEN_PROTOCOL.json').read_text())['case_matrix']}
    by_case.update({case['id']: case for case in json.loads((ROOT / 'docs/V2C_PROTOCOL_AMENDMENT_V1.json').read_text())['additional_case_matrix']})
    if set(by_case) != set(protocol['case_ids']):
        raise ValueError('case metadata mismatch')

    oracle_rows = []
    for row in cases:
        case_id = row['case_id']
        if list(row['findings']) != by_case[case_id]['expected_findings']:
            raise ValueError('authored classification mismatch: ' + case_id)
        decisions = {}
        for method in protocol['experiment_b']['methods']:
            decision, diagnostic = oracle_decision(row, method)
            decisions[method] = {'decision': decision, 'diagnostic': diagnostic}
        oracle_rows.append({'case_id': case_id, 'configuration': row['configuration'],
                            'partition': row['partition'], 'target_fault': case_id in protocol['target_semantic_violation_case_ids'],
                            'reference_fault': case_id in protocol['reference_fault_case_ids'],
                            'observation_fault': case_id in protocol['observation_fault_case_ids'],
                            'authored_finding': row['findings'], 'witness_length': len(row['operations']),
                            'decisions': decisions})
    methods = protocol['experiment_b']['methods']
    oracle_summary = {method: score(oracle_rows, method) for method in methods}

    selection = list(primary['selectors_equal_information'])
    wanted = set(protocol['experiment_a']['case_ids'])
    if {row['case_id'] for row in selection} != wanted:
        raise ValueError('selection case register mismatch')
    for row in selection:
        row['target_fault'] = row['case_id'] in protocol['target_semantic_violation_case_ids']
        row['finding_recognized'] = row.pop('finding_detected')
    main = json.loads((ROOT / 'docs/V2C_FROZEN_PROTOCOL.json').read_text())
    hypothesis_schedule_seconds = 0.0
    hypothesis_generated_schedules = 0
    for domain, configurations in (('refund', main['refund_pairs']), ('inventory', main['inventory_pairs'])):
        for config in configurations:
            if domain == 'refund':
                previous, updated, delta, plans = refund_contract_pair(config)
                extra = {}
            else:
                inventory, previous, updated, delta, plans = inventory_contract_pair(config)
                extra = {'inventory_contract': inventory}
            population = list(plans.values())
            for chosen_seed in protocol['experiment_a']['seeds']:
                started = perf_counter()
                order = hypothesis_pool_order(len(population), chosen_seed)
                hypothesis_schedule_seconds += perf_counter() - started
                hypothesis_generated_schedules += protocol['experiment_a']['hypothesis_generated_examples_per_schedule']
                for case_id in protocol['experiment_a']['case_ids']:
                    if not case_id.startswith(domain + '_'):
                        continue
                    case = by_case[case_id]
                    for budget in protocol['experiment_a']['history_budgets']:
                        histories = candidate_ops = reference_ops = 0
                        first = None
                        for index in order[:budget]:
                            plan = population[index]
                            result = run_case(case, delta, previous, updated, plan, **extra)
                            histories += 1
                            candidate_ops += 2 * len(plan.operations)
                            reference_ops += 2 * len(plan.operations)
                            if any(finding in result['findings'] for finding in case['expected_findings']):
                                first = plan.declaration.witness_id
                                break
                        selection.append({'configuration': config['id'], 'partition': config['partition'],
                                          'case_id': case_id, 'method': 'hypothesis_stateful_pool',
                                          'seed': chosen_seed, 'history_budget': budget,
                                          'histories_executed': histories, 'reference_operations': reference_ops,
                                          'candidate_operations': candidate_ops,
                                          'target_fault': case_id in protocol['target_semantic_violation_case_ids'],
                                          'finding_recognized': first is not None, 'first_witness': first})
    summary = {}
    for method in protocol['experiment_a']['methods']:
        summary[method] = {}
        for budget in protocol['experiment_a']['history_budgets']:
            rows = [row for row in selection if row['method'] == method and row['history_budget'] == budget]
            positives = [row for row in rows if row['target_fault']]
            controls = [row for row in rows if not row['target_fault']]
            summary[method][str(budget)] = {'positive_seed_runs': len(positives),
                'positive_finding_recognized': sum(row['finding_recognized'] for row in positives),
                'control_seed_runs': len(controls),
                'control_change_recognized': sum(row['finding_recognized'] for row in controls),
                'histories': sum(row['histories_executed'] for row in rows),
                'candidate_operations': sum(row['candidate_operations'] for row in rows),
                'reference_operations': sum(row['reference_operations'] for row in rows)}
    return {'experiment_a': {'rows': selection, 'summary': summary,
                             'hypothesis_schedule_seconds': hypothesis_schedule_seconds,
                             'hypothesis_generated_schedules': hypothesis_generated_schedules},
            'experiment_b': {'rows': oracle_rows, 'summary': oracle_summary,
                             'target_fault_rows': sum(row['target_fault'] for row in oracle_rows),
                             'correct_target_rows': sum(not row['target_fault'] for row in oracle_rows)},
            'limitations': protocol['limitations']}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    protocol, protocol_digest = read_protocol()
    output = args.output_dir
    if output.exists():
        raise FileExistsError('refusing to replace existing research evidence: ' + str(output))
    start = perf_counter()
    primary = run_v2c()
    comparison = compare(protocol, primary)
    primary_text = json.dumps(primary, sort_keys=True, indent=2) + '\n'
    comparison.update({'schema_version': 1, 'scope': 'UNSIGNED_SYNTHETIC_RESEARCH_ONLY',
                       'protocol_sha256': protocol_digest,
                       'primary_sha256': sha256(primary_text.encode()).hexdigest(),
                       'runtime_seconds': perf_counter() - start,
                       'peak_rss_bytes_linux': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024})
    output.mkdir(parents=True)
    (output / 'primary.json').write_text(primary_text)
    comparison_text = json.dumps(comparison, sort_keys=True, indent=2) + '\n'
    (output / 'comparison.json').write_text(comparison_text)
    (output / 'SHA256SUMS').write_text(
        f"{sha256(primary_text.encode()).hexdigest()}  primary.json\n"
        f"{sha256(comparison_text.encode()).hexdigest()}  comparison.json\n")
    print(json.dumps({'protocol_sha256': protocol_digest, 'output_dir': str(output),
                      'experiment_a': comparison['experiment_a']['summary'],
                      'experiment_b': comparison['experiment_b']['summary'],
                      'runtime_seconds': comparison['runtime_seconds']}, sort_keys=True))


if __name__ == '__main__':
    main()
