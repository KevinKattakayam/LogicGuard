"""Manually reasoned corrective-candidate and overfitting regressions."""
import json
from hashlib import sha256
from pathlib import Path
import pytest
from backend.app.contracts.models import TransitionContract
from backend.app.experimental.external_adapter.adapter import AdapterConfig
from backend.app.experimental.external_adapter.correction import (
    CANDIDATES,nearby,scenario_sets,adapter_for,original_evidence,hypothesis,validate_candidate)
from backend.app.experimental.external_adapter.runner import run_plan
from backend.app.experimental.external_adapter.recommendation import from_evidence


def fixture():
    contract=TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())
    target_hash=sha256(Path('backend/app/experimental/external_adapter/target.py').read_bytes()).hexdigest()
    return contract,AdapterConfig(contract_hash=contract.authority_hash(),target_build_sha256=target_hash)


@pytest.mark.parametrize('fault,expected,actual',[
    ('stale_pending','APPROVAL_LIMIT','APPROVED'),
    ('aggregate_bypass','AGGREGATE_CAP','PAID'),
    ('duplicate_retry','ALREADY_PAID','PAID'),
])
def test_original_faults_are_independent_reference_discrepancies(fault,expected,actual):
    contract,config=fixture();plan,run,confirmation=original_evidence(contract,config,fault)
    assert run.status=='DISCREPANCY' and confirmation.status=='CONFIRMED'
    assert run.expected[run.first_discrepancy_index].reason==expected
    assert run.actual[run.first_discrepancy_index].reason==actual
    assert run.witness_id==plan.trace_id and not run.signed_release_authority


@pytest.mark.parametrize('fault,partial',[
    ('stale_pending','stale_exact_guard'),
    ('aggregate_bypass','cap_exact_guard'),
    ('duplicate_retry','retry_exact_guard'),
])
def test_witness_only_partial_corrections_fail_nearby_business_cases(fault,partial):
    contract,config=fixture();original,_,_=original_evidence(contract,config,fault)
    adapter=adapter_for(contract,config,partial)
    assert run_plan(contract,original,adapter).status=='MATCH'
    nearby_result=run_plan(contract,nearby(contract)[fault],adapter)
    assert nearby_result.status=='DISCREPANCY'


def test_unrelated_retry_regression_and_overrestrictive_retry_are_detected():
    contract,config=fixture()
    stale_plan,stale_run,_=original_evidence(contract,config,'stale_pending')
    assert run_plan(contract,stale_plan,adapter_for(contract,config,'duplicate_retry')).status=='MATCH'
    retry_plan,_,_=original_evidence(contract,config,'duplicate_retry')
    assert run_plan(contract,retry_plan,adapter_for(contract,config,'duplicate_retry')).status=='DISCREPANCY'
    assert run_plan(contract,retry_plan,adapter_for(contract,config,'retry_always_denied')).status=='MATCH'
    approved=nearby(contract)['approved_retry']
    correct=run_plan(contract,approved,adapter_for(contract,config,'correct'))
    restrictive=run_plan(contract,approved,adapter_for(contract,config,'retry_always_denied'))
    assert correct.status=='MATCH' and correct.expected[-1].reason=='PAID'
    assert restrictive.status=='DISCREPANCY' and restrictive.actual[-1].reason=='ALREADY_PAID'


def test_candidate_identity_bounds_and_no_automatic_release():
    contract,config=fixture();plan,original,_=original_evidence(contract,config,'stale_pending')
    record=hypothesis(contract,config,'stale_pending','correct',original)
    assert record.original_witness_id==plan.trace_id and not record.signed_release_authority
    plans=scenario_sets(contract,'stale_pending')['witness_only']
    good=validate_candidate(contract,config,record,plans,'witness_only')
    assert good.decision=='BOUNDED_PASS' and good.human_review_required and not good.signed_release_authority
    with pytest.raises(ValueError,match='integrity'):
        validate_candidate(contract,config,record.model_copy(update={'candidate_identity':'0'*64}),plans,'witness_only')
    with pytest.raises(ValueError,match='budget'):
        validate_candidate(contract,config,record,plans,'witness_only',operation_budget=91)
    empty=validate_candidate(contract,config,record,plans,'witness_only',trace_budget=0)
    assert empty.decision=='UNRESOLVED' and empty.unresolved


def test_frozen_matrix_retains_negative_results_and_no_false_rejections():
    data=json.loads(Path('benchmarks/raw/phase13_correction_evaluation_corrected.json').read_text())
    assert len(data['rows'])==sum(len(x) for x in CANDIDATES.values())*4
    for strategy,correct,wrong_pass in (
        ('witness_only',3,7),('fixed',3,4),('broad',3,0),('contract_directed',3,0)):
        rows=[x for x in data['rows'] if x['strategy']==strategy]
        assert sum(x['decision']=='BOUNDED_PASS' and x['candidate_mode']=='correct' for x in rows)==correct
        assert sum(x['decision']=='BOUNDED_PASS' and x['candidate_mode']!='correct' for x in rows)==wrong_pass
        assert not any(x['decision']=='UNRESOLVED' for x in rows)


def test_recommendation_requires_underlying_evidence_and_human_review():
    original_raw=json.loads(Path('benchmarks/raw/phase13_correction_evaluation.json').read_text())
    with pytest.raises(ValueError,match='identity'):
        from_evidence(original_raw['original_defects'][0],original_raw['rows'][0])
    data=json.loads(Path('benchmarks/raw/phase13_correction_evaluation_corrected.json').read_text())
    original=next(x for x in data['original_defects'] if x['fault']=='stale_pending')
    good=next(x for x in data['rows'] if x['original_fault']=='stale_pending' and
              x['candidate_mode']=='correct' and x['strategy']=='broad')
    assert original['candidate_identity']==good['hypothesis']['original_candidate_identity']
    report=from_evidence(original,good)
    assert report.decision=='BOUNDED_PASS' and report.human_review_required
    assert not report.signed_release_authority and report.checked_trace_ids
    altered=dict(good, tested=[])
    with pytest.raises(ValueError,match='incomplete'):
        from_evidence(original,altered)
    with pytest.raises(ValueError,match='incomplete'):
        from_evidence(original,altered|{'original_replay_statuses':['MATCH','DISCREPANCY']})
    with pytest.raises(ValueError,match='identity'):
        from_evidence(original,good|{'candidate_identity':'0'*64})
