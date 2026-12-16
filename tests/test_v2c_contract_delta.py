"""V2-C manually reasoned relational and evidence-integrity controls."""
from hashlib import sha256
from pathlib import Path
import json
from copy import deepcopy
import pytest
from backend.app.experimental.cross_domain.models import InventoryContract,InventoryOperation
from backend.app.experimental.cross_domain.planning import inventory_plans
from backend.app.experimental.cross_domain.target import InventoryTarget
from backend.app.experimental.cross_domain.properties import check_inventory
from backend.app.experimental.contract_delta.temporal import check_inventory_v2
from backend.app.experimental.contract_delta.models import DeltaWitness,RelationalDelta
from backend.app.experimental.contract_delta.witnesses import PairedPlan,refund_contract_pair,inventory_contract_pair
from backend.app.experimental.contract_delta.runner import run_case,verify_evidence
from scripts.v2c_contract_delta_experiment import run

ROOT=Path(__file__).resolve().parents[1]
PROTOCOL=json.loads((ROOT/'docs/V2C_FROZEN_PROTOCOL.json').read_text())

def pair(domain):
    conf=(PROTOCOL['refund_pairs'] if domain=='refund' else PROTOCOL['inventory_pairs'])[0]
    if domain=='refund':old,new,delta,plans=refund_contract_pair(conf);return old,new,delta,plans,{}
    base,old,new,delta,plans=inventory_contract_pair(conf)
    return old,new,delta,plans,{'inventory_contract':base}


def test_v2b_common_mode_negative_and_temporal_revision():
    c=InventoryContract();plans={p.obligation_id:p for p in inventory_plans(c,8,4)}
    p=plans['CONFIRM_BEFORE_FULFIL'];target=InventoryTarget(c,'CONFIRM_BYPASS')
    try:obs=tuple(target.execute(x) for x in p.operations)
    finally:target.close()
    assert check_inventory(c,p.operations,obs).status=='SATISFIED'
    assert check_inventory_v2(c,p.operations,obs).violations==('TEMPORAL_CONFIRM_BEFORE_FULFIL',)
    for name in ('PARTIAL_RELEASE','SHIPMENT_RETRY'):
        p=plans[name];t=InventoryTarget(c)
        try:good=tuple(t.execute(x) for x in p.operations)
        finally:t.close()
        assert check_inventory_v2(c,p.operations,good).status=='SATISFIED'


def test_rejected_confirmation_does_not_authorize_fulfilment():
    c=InventoryContract()
    ops=(InventoryOperation(kind='RECEIVE',operation_id='a',product='p1',quantity=5),
         InventoryOperation(kind='RESERVE',operation_id='b',product='p1',reservation='r1',owner='a1',quantity=5),
         InventoryOperation(kind='CONFIRM',operation_id='c',reservation='r1',owner='a2'),
         InventoryOperation(kind='FULFILL',operation_id='d',reservation='r1',owner='a1',shipment='s1',quantity=2))
    t=InventoryTarget(c)
    try:good=tuple(t.execute(x) for x in ops)
    finally:t.close()
    assert not good[2].accepted and not good[3].accepted
    assert check_inventory_v2(c,ops,good).status=='SATISFIED'
    bad=InventoryTarget(c,'CONFIRM_BYPASS')
    try:observed=tuple(bad.execute(x) for x in ops)
    finally:bad.close()
    assert observed[3].accepted
    assert 'TEMPORAL_CONFIRM_BEFORE_FULFIL' in check_inventory_v2(c,ops,observed).violations


def test_declared_change_and_preservation_worlds():
    for domain in ('refund','inventory'):
        old,new,delta,plans,extra=pair(domain)
        prefix='CHANGE_BOUNDARY' if domain=='refund' else 'CHANGE_PARTIAL'
        case=next(x for x in PROTOCOL['case_matrix'] if x['id']==domain+'_expected')
        result=run_case(case,delta,old,new,plans[prefix],**extra)
        assert result['findings']==('EXPECTED_CHANGE',) and verify_evidence(result)
        assert result['reference_change_indices']==result['target_change_indices']
        preserve=next(x for x in PROTOCOL['case_matrix'] if x['id']==domain+'_preserved')
        result=run_case(preserve,delta,old,new,plans[preserve['witness']],**extra)
        assert result['findings']==('BOUNDED_PRESERVATION',)


def test_distinct_old_and_new_defects_are_not_inherited():
    old,new,delta,_,extra=pair('inventory')
    ops=(InventoryOperation(kind='RECEIVE',operation_id='a',product='p1',quantity=8),
         InventoryOperation(kind='RESERVE',operation_id='b',product='p1',reservation='r1',owner='a1',quantity=8),
         InventoryOperation(kind='CONFIRM',operation_id='c',reservation='r1',owner='a2'),
         InventoryOperation(kind='CONFIRM',operation_id='d',reservation='r1',owner='a1'),
         InventoryOperation(kind='FULFILL',operation_id='e',reservation='r1',owner='a1',shipment='s1',quantity=8),
         InventoryOperation(kind='RETRY',operation_id='f',reservation='r1',owner='a1',shipment='s1'))
    witness=DeltaWitness(domain='inventory',witness_id='manual-mixed-faults',obligation_id='OWNER_AND_RETRY',
        family='PRESERVATION',operation_ids=tuple(x.operation_id for x in ops),expected_reference_difference=False)
    case={'id':'mixed_faults','domain':'inventory','old_target':'SKIP_OWNER','new_target':'DUPLICATE_RETRY','new_reference':'correct'}
    result=run_case(case,delta,old,new,PairedPlan(witness,ops),**extra)
    assert 'INHERITED_VIOLATION' not in result['findings']
    assert 'UNINTENDED_REGRESSION' in result['findings']
    assert result['properties_v2']['previous_target']['violations']!=result['properties_v2']['updated_target']['violations']


def test_retained_case_records_verify_and_tampering_is_detected():
    raw=json.loads((ROOT/'benchmarks/raw/v2c_corrected_exploratory.json').read_text())
    row=raw['cases'][0]
    assert verify_evidence(row)
    for change in (
        lambda x:x['delta'].update(delta_id='tampered'),
        lambda x:x.update(observation_mapping='OTHER'),
        lambda x:x['operations'].reverse(),
        lambda x:x['candidate_identities'].update(updated='substituted'),
        lambda x:x['worlds']['updated_target'].pop(),
    ):
        altered=deepcopy(row);change(altered)
        assert not verify_evidence(altered)


def test_protocol_hashes_and_explicit_matrix():
    assert sha256((ROOT/'docs/V2C_FROZEN_PROTOCOL.json').read_bytes()).hexdigest()=='f80ba64f8c2021952bb299fe52ca7e059cbfd2c3f48fa831efc3e1ec0d54eaec'
    assert all(x['expected_findings'] for x in PROTOCOL['case_matrix'])
    assert len(PROTOCOL['case_matrix'])==16
    assert len(json.loads((ROOT/'docs/V2C_PROTOCOL_AMENDMENT_V1.json').read_text())['additional_case_matrix'])==4


def test_independent_evidence_review_requires_frozen_case_and_trusted_identity():
    from backend.app.experimental.contract_delta.evidence_review import verify_against_case
    from backend.app.experimental.contract_delta.runner import seal_evidence
    result=json.loads((ROOT/'benchmarks/raw/v2c_corrected_exploratory.json').read_text())
    row=result['cases'][0];case=next(x for x in PROTOCOL['case_matrix'] if x['id']==row['case_id'])
    trusted=row['integrity_sha256']
    assert verify_against_case(row,case,trusted_record_sha256=trusted)
    assert not verify_against_case(row,case,trusted_record_sha256='0'*64)
    for change in (
        lambda x:x['delta'].update(previous_contract_hash='0'*64),
        lambda x:x['properties_v2'].pop('updated_target'),
        lambda x:x['candidate_identities'].update(updated='substituted'),
        lambda x:x.update(observation_mapping='INVENTORY_BUSINESS_V1'),
    ):
        altered=deepcopy(row);change(altered)
        altered=seal_evidence(altered)
        assert not verify_against_case(altered,case,trusted_record_sha256=trusted)


def test_specification_and_terminal_negative_controls_are_separate():
    from scripts.v2c_spec_discrimination import run as spec_run
    from scripts.v2c_terminal_negative import run as terminal_run
    spec=spec_run();assert len(spec['rows'])==144
    assert any(x['method']=='mutation_assisted' and x['status']=='OBSERVABLY_DISTINGUISHED' for x in spec['rows'])
    terminal=terminal_run();x=terminal['original']
    assert not x['old_final_accepted'] and x['new_final_accepted']
    assert x['new_reference_target_agree'] and terminal['replay_confirmed']
    assert all(p['status']=='SATISFIED' for p in x['properties'].values())
