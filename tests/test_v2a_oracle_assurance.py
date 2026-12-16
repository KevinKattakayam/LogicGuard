"""Manually reasoned V2-A controls; experimental classifications only."""
from pathlib import Path
import json
import inspect

from backend.app.contracts.models import TransitionContract
from backend.app.demo.service import RefundService
from backend.app.planner.synthesis import synthesize
from backend.app.reference.model import ReferenceModel
from backend.app.experimental.oracle_assurance import properties
from backend.app.experimental.oracle_assurance.properties import check_properties
from backend.app.experimental.oracle_assurance.worlds import run_world
from backend.app.experimental.oracle_assurance.mutations import (
    SpecificationMutation,construct,shared_pool,select,discriminate)
from backend.app.experimental.oracle_assurance.metamorphic import (
    account_rename,unrelated_account,paid_retry,invalid_activation_commutation)
from scripts.v2a_oracle_experiment import _contract,_mutation,run,FROZEN_SHA256

ROOT=Path(__file__).resolve().parents[1]

def base():
    return TransitionContract.model_validate_json((ROOT/'examples/approved_contract.json').read_text())

def plan(contract,name):
    return next(p for p in synthesize(contract) if p.obligation_id.endswith(':'+name))


def test_property_checker_is_separate_and_detects_financial_change():
    assert 'backend.app.reference' not in inspect.getsource(properties)
    c=base();p=plan(c,'retry')
    target=RefundService(c,fault='retry_reset')
    try: observations=tuple(target.execute(op) for op in p.operations)
    finally: target.db.close()
    result=check_properties(c,p.operations,observations)
    assert result.status=='VIOLATED'
    assert {'NO_RETRY_FINANCIAL_CHANGE','PAID_LEDGER_CONSISTENCY'}<=set(result.violations)
    correct=ReferenceModel(c)
    assert check_properties(c,p.operations,tuple(correct.apply(op) for op in p.operations)).status=='SATISFIED'
    assert check_properties(c,p.operations,observations[:-1]).status=='UNRESOLVED'


def test_controlled_worlds_and_raw_observation_channel():
    c=base();pending=plan(c,'pending');retry=plan(c,'retry');settled=plan(c,'settled')
    controls=[('correct',pending,'correct',None,None,'BOUNDED_AGREEMENT'),
              ('application',pending,'stale_pending',None,None,'APPLICATION_DISCREPANCY'),
              ('reference',pending,'correct','STALE_APPROVAL_OUTPUT',None,'REFERENCE_DISAGREEMENT'),
              ('shared',retry,'retry_reset','DUPLICATE_RETRY_OUTPUT',None,'SHARED_SEMANTIC_VIOLATION'),
              ('observation',settled,'correct',None,'DROP_FINAL_LEDGER','OBSERVATION_CONFLICT')]
    for _,p,candidate,rf,of,expected in controls:
        r=run_world(c,p,candidate=candidate,reference_fault=rf,observation_fault=of)
        assert r.classification==expected
        assert r.scope=='UNSIGNED_V2A_EXPERIMENT' and r.human_review_required
        assert r.raw_final_ledger_matches_candidate
    shared=run_world(c,retry,candidate='retry_reset',reference_fault='DUPLICATE_RETRY_OUTPUT')
    assert not shared.differential_indices and 'NO_RETRY_FINANCIAL_CHANGE' in shared.reference_violations
    observation=run_world(c,settled,observation_fault='DROP_FINAL_LEDGER')
    assert not observation.raw_final_ledger_matches_normalized
    assert observation.schema_version==2
    assert len(observation.operations)==len(observation.reference_observations)==len(observation.candidate_observations)
    assert observation.raw_candidate_observations[-1]['ledger'] != observation.candidate_observations[-1]['ledger']
    assert tuple(tuple(row) for row in observation.raw_candidate_observations[-1]['ledger']) == observation.raw_sql_final_ledger


def test_draft_mutation_identity_and_budget_classification():
    c=base();pool=shared_pool(c)
    m=_mutation(c,'PENDING_POLICY_SUBSTITUTION')
    ready=construct(c,m)
    assert ready.status=='READY' and ready.contract.approval.status=='DRAFT'
    assert c.approval.status=='APPROVED' and ready.contract.authority_hash()!=c.authority_hash()
    chosen=select(pool,m,'contract_directed_clause_rank',7)
    assert discriminate(c,m,chosen,history_budget=1,operation_budget=12,declared_pool_size=len(pool)).status=='OBSERVABLY_DISTINGUISHED'
    assert discriminate(c,m,chosen,history_budget=0,operation_budget=12,declared_pool_size=len(pool)).status=='NOT_DISTINGUISHED_WITHIN_BUDGET'
    assert construct(c,_mutation(c,'REQUIRED_INVARIANT_OMISSION')).status=='INVALID_MUTATION'
    assert construct(c,_mutation(c,'UNSUPPORTED_OWNERSHIP_CLAUSE')).status=='UNSUPPORTED_MUTATION'
    altered=m.model_copy(update={'original_contract_hash':'0'*64})
    assert construct(c,altered).status=='INVALID_MUTATION'
    assert discriminate(c,_mutation(c,'NEW_ACCOUNT_CAP_PLUS_ONE'),(plan(c,'pending'),),
                        history_budget=1,operation_budget=12,declared_pool_size=1).status=='EQUIVALENT_WITHIN_DECLARED_POOL'


def test_metamorphic_preconditions_and_relations():
    c=base();p=plan(c,'pending')
    assert account_rename(c,p,'correct').status=='SATISFIED'
    assert account_rename(c,p,'stale_pending').status=='SATISFIED'  # renaming cannot expose this fault
    assert paid_retry(c,'correct').status=='SATISFIED'
    assert paid_retry(c,'retry_reset').status=='VIOLATED'
    assert invalid_activation_commutation(c).status=='INAPPLICABLE'
    spec=next(x for x in json.loads((ROOT/'docs/V2A_FROZEN_PROTOCOL.json').read_text())['configurations']
              if x['id']=='dev_small_cap')
    small=_contract(ROOT,spec)
    assert unrelated_account(small,'correct').status=='SATISFIED'
    assert unrelated_account(small,'cross_account_cap').status=='VIOLATED'


def test_frozen_protocol_and_experimental_authority():
    import hashlib
    assert hashlib.sha256((ROOT/'docs/V2A_FROZEN_PROTOCOL.json').read_bytes()).hexdigest()==FROZEN_SHA256
    result=run()
    assert len(result['worlds'])==21
    assert all(x['actual']==x['expected'] for x in result['worlds'])
    assert len(result['replays'])==12 and all(x['same_effect'] for x in result['replays'])
    assert len(result['mutation_discrimination'])==292
    assert result['scope']=='UNSIGNED_V2A_EXPERIMENT'
    assert result['schema_version']==2 and result['evidence_correction_of_sha256']=='98dc25feea7a759bf7c939c3f75320bdef8e18bf92841f571019b73078121218'
    assert len(result['worlds'][0]['report']['operations'])==result['worlds'][0]['operations']


def test_exploratory_terminal_property_gap_is_not_hidden():
    from scripts.v2a_oracle_sensitivity import run as sensitivity
    result=sensitivity()
    gap=result['terminal_negative_control']
    assert gap['correct_reference_final_status']=='REJECTED'
    assert gap['faulty_candidate_final_status']=='APPROVED'
    assert gap['classification']=='BOUNDED_AGREEMENT'
    assert gap['reference_candidate_agree_after_controlled_output_fault']
    assert gap['frozen_property_assessment']['status']=='SATISFIED'
    assert gap['fresh_replay_same_classification']
    assert all(x['status']=='OBSERVABLY_DISTINGUISHED' for x in result['full_pool_sensitivity'])
