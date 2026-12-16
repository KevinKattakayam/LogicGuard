"""Regression checks for the frozen, unsigned synthetic comparison."""
import json
from pathlib import Path

from benchmarks.oarcda_matched import read_protocol, hypothesis_pool_order, oracle_decision

ROOT = Path(__file__).resolve().parents[1]


def retained(case_id):
    cases = json.loads((ROOT / 'benchmarks/raw/v2c_corrected_exploratory.json').read_text())['cases']
    return next(row for row in cases if row['case_id'] == case_id and row['configuration'].endswith('dev'))


def test_protocol_binds_source_and_case_register():
    protocol, digest = read_protocol()
    assert len(protocol['case_ids']) == 20
    assert len(protocol['target_semantic_violation_case_ids']) == 8
    assert digest == (ROOT / 'benchmarks/OARCDA_MATCHED_PROTOCOL.sha256').read_text().split()[0]


def test_hypothesis_pool_schedule_is_seeded_complete_and_fault_blind():
    assert hypothesis_pool_order(5, 7) == hypothesis_pool_order(5, 7)
    assert set(hypothesis_pool_order(6, 19)) == set(range(6))
    assert hypothesis_pool_order(5, 7) != hypothesis_pool_order(5, 19)


def test_common_mode_violation_and_reference_fault_remain_distinct():
    shared = retained('refund_shared')
    reference_fault = retained('refund_reference_output')
    assert oracle_decision(shared, 'reference_comparison')[0] == 'NO_DEFECT'
    assert oracle_decision(shared, 'oracle_audited_relational')[0] == 'DEFECT'
    assert oracle_decision(reference_fault, 'reference_comparison')[0] == 'DEFECT'
    assert oracle_decision(reference_fault, 'oracle_audited_relational')[0] == 'UNRESOLVED'


def test_missing_observation_and_coverage_gap_cannot_be_no_defect():
    assert oracle_decision(retained('refund_observation'), 'oracle_audited_relational')[0] == 'UNRESOLVED'
    assert oracle_decision(retained('inventory_observation'), 'oracle_audited_relational')[0] == 'UNRESOLVED'
    assert oracle_decision(retained('refund_coverage_gap'), 'oracle_audited_relational')[0] == 'UNRESOLVED'
    assert oracle_decision(retained('inventory_coverage_gap'), 'oracle_audited_relational')[0] == 'UNRESOLVED'
