"""Mechanism equivalence and bounded experimental comparison controls."""
from pathlib import Path
from backend.app.contracts.models import TransitionContract
from backend.app.experimental.concurrent.scenarios import compile_scenarios
from backend.app.experimental.concurrent.execute import execute_scenario
from backend.app.experimental.concurrent.checker import check_history
from backend.app.experimental.concurrent.sequential_adapter import execute_ctdws
from backend.app.experimental.concurrent.counterfactual import diagnose,minimize_witness,violation_kind
from benchmarks.phase10d_matrix import contracts,matrix
from benchmarks.phase10d_compare import compare_pair,require_frozen_inputs


def contract():
    return TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())


def test_frozen_applicability_precedes_outcomes():
    require_frozen_inputs()
    rows=matrix()['rows']
    assert len(rows)==216
    assert sum(x['candidate']=='split_cap' and x['applicability']=='READY' for x in rows)==12
    assert sum(x['candidate']=='split_retry' and x['applicability']=='READY' for x in rows)==12
    assert any(x['generator_status']=='UNRESOLVED' for x in rows)


def test_full_original_ctdws_on_equivalent_target():
    for name,c in contracts()[:4]:
        controls=execute_ctdws(c)
        assert controls and all(x.status=='COMPLETE' and not x.discrepancies for x in controls),name
        for fault in ('split_cap','split_retry'):
            serial=execute_ctdws(c,fault=fault)
            assert [x.plan_id for x in serial]==[x.plan_id for x in controls]
            assert all(x.status=='COMPLETE' and not x.discrepancies for x in serial),name
    known_serial_fault=execute_ctdws(contract(),fault='stale_pending')
    assert any(x.discrepancies for x in known_serial_fault)


def test_selector_costs_and_independent_checker_agree():
    c=contract();scenario=compile_scenarios(c)[0]
    for strategy in ('seeded_random','bounded_exhaustive','contract_directed','contract_directed_no_priority'):
        row=compare_pair(c,'test',scenario,None,strategy,0,12,120,False)
        assert row['candidate_operations_attempted']==sum(x['candidate_operations_attempted'] for x in row['histories'])
        assert row['candidate_operations_attempted']<=120
        assert all(x['status']=='VALID_EXPLANATION_FOUND' for x in row['histories'])
        assert all(x['independent_status']==x['status'] for x in row['histories'])


def test_fault_reduction_and_counterfactuals_preserve_business_identity():
    c=contract();scenarios={x.obligation_id.rsplit(':',1)[-1]:x for x in compile_scenarios(c)}
    for name,fault,wanted in (('capacity_competition','split_cap','ACCOUNT_CAP_EXCEEDED'),
                              ('same_refund_retry','split_retry','DUPLICATE_FINANCIAL_EFFECT')):
        scenario=scenarios[name]
        original=execute_scenario(c,scenario,fault=fault)
        assert check_history(c,original).status=='NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'
        assert violation_kind(c,scenario,original)==wanted
        reduction=minimize_witness(c,scenario,original,fault=fault)
        assert reduction.status in ('UNCHANGED','REDUCED')
        assert reduction.attempts<=12
        diagnosis=diagnose(c,scenario,original,fault=fault)
        assert diagnosis['status']=='COMPLETE'
        assert [x['status'] for x in diagnosis['worlds']]==['VALID_EXPLANATION_FOUND']*2
        assert diagnosis['adaptive_worlds']==diagnosis['exhaustive_worlds']==2


def test_split_retry_reverse_serial_order_preserves_retry_provenance():
    c=contract();scenario=compile_scenarios(c)[1]
    h=execute_scenario(c,scenario,fault='split_retry',overlap=False,reverse=True)
    assert check_history(c,h).status=='VALID_EXPLANATION_FOUND'
