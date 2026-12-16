"""Manually reasoned V2-B controls; no release-authority assertions are weakened."""
from pathlib import Path
from hashlib import sha256
import inspect,json
import pytest
from backend.app.contracts.models import TransitionContract
from backend.app.planner.synthesis import synthesize
from backend.app.reference.model import ReferenceModel
from backend.app.demo.service import RefundService
from backend.app.experimental.oracle_assurance.worlds import run_world
from backend.app.experimental.cross_domain.models import (
    InventoryContract,InventoryOperation,SemanticObligation,ObligationGraph)
from backend.app.experimental.cross_domain.planning import inventory_plans,inventory_graph,refund_graph
from backend.app.experimental.cross_domain.reference import InventoryReference
from backend.app.experimental.cross_domain.target import InventoryTarget
from backend.app.experimental.cross_domain.properties import check_inventory
from backend.app.experimental.cross_domain import properties, target
from backend.app.experimental.cross_domain.runner import run_inventory,replay_inventory,compare_trace
from backend.app.experimental.cross_domain.mutations import InventoryMutation,CLAUSE,discriminate,select
from backend.app.experimental.cross_domain.refund_terminal import check_refund_v2
from scripts.v2b_cross_domain_experiment import run

ROOT=Path(__file__).resolve().parents[1]

def setup(q=8,p2=4):
    c=InventoryContract();plans=inventory_plans(c,q,p2)
    return c,{x.obligation_id:x for x in plans}


def test_inventory_contract_semantics_and_independent_implementations():
    c,plans=setup()
    assert 'cross_domain.reference' not in inspect.getsource(properties)
    assert 'cross_domain.reference' not in inspect.getsource(target)
    assert len(inventory_graph(tuple(plans.values())).nodes)==9
    for plan in plans.values():
        result=run_inventory(c,plan)
        assert result['classification']=='BOUNDED_AGREEMENT'
        assert result['candidate_properties']['status']=='SATISFIED'
        assert result['scope']=='UNSIGNED_EXPERIMENT_ONLY' and result['human_review_required']
    partial=run_inventory(c,plans['PARTIAL_RELEASE'])
    stock=partial['actual'][-1]['stock'][0]
    record=partial['actual'][-1]['reservations'][0]
    assert (stock['received'],stock['shipped'],stock['on_hand'],stock['available'])==(8,4,4,4)
    assert (record['quantity'],record['fulfilled'],record['status'])==(8,4,'CANCELLED')
    c2,p2=setup(13,5)
    x=run_inventory(c2,p2['PARTIAL_RELEASE'])['actual'][-1]['stock'][0]
    assert (x['received'],x['shipped'],x['on_hand'],x['available'])==(13,6,7,7)


def test_faults_reference_disagreement_and_observation_conflict():
    c,plans=setup()
    cases={'OVER_RESERVE':('PRODUCT_CAPACITY','NONNEGATIVE_CAPACITY'),
      'RELEASE_ORIGINAL':('PARTIAL_RELEASE','AVAILABLE_RESERVATION_ACCOUNTING'),
      'DUPLICATE_RETRY':('SHIPMENT_RETRY','SHIPMENT_IDEMPOTENCE'),
      'CROSS_PRODUCT_STOCK':('PRODUCT_ISOLATION','NONNEGATIVE_CAPACITY'),
      'SKIP_OWNER':('OWNER_ISOLATION','OWNER_ISOLATION')}
    for fault,(name,violation) in cases.items():
        result=run_inventory(c,plans[name],target_fault=fault)
        assert result['classification']=='APPLICATION_DISCREPANCY'
        assert violation in result['candidate_properties']['violations']
    assert run_inventory(c,plans['CONFIRM_BEFORE_FULFIL'],target_fault='CONFIRM_BYPASS')['classification']=='UNRESOLVED_DISAGREEMENT'
    assert run_inventory(c,plans['PARTIAL_RELEASE'],reference_fault='RELEASE_ORIGINAL')['classification']=='REFERENCE_DISAGREEMENT'
    shared=run_inventory(c,plans['PARTIAL_RELEASE'],target_fault='RELEASE_ORIGINAL',reference_fault='RELEASE_ORIGINAL')
    assert shared['classification']=='SHARED_SEMANTIC_VIOLATION' and not shared['differential_indices']
    gap=run_inventory(c,plans['CONFIRM_BEFORE_FULFIL'],target_fault='CONFIRM_BYPASS',reference_fault='CONFIRM_BYPASS')
    assert gap['classification']=='BOUNDED_AGREEMENT' and not gap['candidate_properties']['violations']
    obs=run_inventory(c,plans['PARTIAL_RELEASE'],observation_fault='DROP_FINAL_STOCK')
    assert obs['classification']=='OBSERVATION_CONFLICT' and not obs['actual'][-1]['stock'] and obs['raw_sql_final_stock']


def test_properties_abstain_on_missing_observation_and_ownership():
    c,plans=setup();p=plans['OWNER_ISOLATION']
    ref=InventoryReference(c);observed=tuple(ref.apply(x) for x in p.operations)
    assert check_inventory(c,p.operations,observed).status=='SATISFIED'
    assert check_inventory(c,p.operations,observed[:-1]).status=='UNRESOLVED'
    assert check_inventory(c,p.operations,observed[:-1]+(observed[-1].model_copy(update={'stock':()}),)).status=='UNRESOLVED'
    with pytest.raises(ValueError):InventoryOperation(kind='RESERVE',operation_id='bad',product='p1',owner='a1',reservation='r1',quantity=0)
    with pytest.raises(ValueError):InventoryContract(products=('p1','p1'))


def test_replay_is_bounded_and_identity_bound():
    c,plans=setup();p=plans['PARTIAL_RELEASE']
    first=run_inventory(c,p,target_fault='RELEASE_ORIGINAL')
    repeat=replay_inventory(c,p,target_fault='RELEASE_ORIGINAL',original=first,attempts=2)
    assert repeat['confirmed'] and repeat['executions']==2
    assert repeat['candidate_operations']==2*len(p.operations)
    with pytest.raises(ValueError):replay_inventory(c,plans['SHIPMENT_RETRY'],original=first)
    with pytest.raises(ValueError):replay_inventory(c,p,attempts=4)


def test_graph_domain_bindings_are_explicit():
    c,plans=setup();g=inventory_graph(tuple(plans.values()))
    assert all(x.domain=='inventory' and x.source_clause.startswith('inventory-v1:') and x.witness_id for x in g.nodes)
    assert any(x.related for x in g.nodes)
    original=TransitionContract.model_validate_json((ROOT/'examples/approved_contract.json').read_text())
    rg=refund_graph(original)
    assert all(x.domain=='refund' for x in rg.nodes)
    assert g.identity()!=rg.identity()
    with pytest.raises(ValueError):ObligationGraph(nodes=(g.nodes[0],g.nodes[0]))
    with pytest.raises(ValueError):ObligationGraph(nodes=(g.nodes[0].model_copy(update={'related':('unknown',)}),))


def test_specification_mutations_and_selection_bounds():
    c,plans=setup();pool=tuple(plans.values())
    for operator,name in [('RELEASE_ORIGINAL','PARTIAL_RELEASE'),('PERMIT_EXCESS_FULFILMENT','FULFILMENT_BOUND'),
          ('REMOVE_PRODUCT_ISOLATION','PRODUCT_ISOLATION'),('REMOVE_OWNER_ISOLATION','OWNER_ISOLATION'),
          ('PERMIT_DUPLICATE_SHIPMENT','SHIPMENT_RETRY'),('REOPEN_COMPLETED','TERMINAL_PRESERVATION')]:
        m=InventoryMutation(mutation_id=operator,original_contract_hash=c.content_hash(),clause_id=CLAUSE[operator],
                            operator=operator,assumption='author controlled')
        single=(plans[name],)
        r=discriminate(c,m,single,history_budget=1,operation_budget=12,declared_pool_size=1)
        assert r.status=='OBSERVABLY_DISTINGUISHED' and r.histories==1
        assert select(pool,m,'random',7)==select(pool,m,'random',7)
        assert select(pool,m,'obligation_directed',0)[0].obligation_id==name
        assert discriminate(c,m,single,history_budget=0,operation_budget=12,declared_pool_size=1).status=='NOT_DISTINGUISHED_WITHIN_BUDGET'
    for operator,status in [('REMOVE_REQUIRED_CONSERVATION','INVALID_MUTATION'),('POLICY_VERSION_SCOPE','UNSUPPORTED_MUTATION')]:
        m=InventoryMutation(mutation_id=operator,original_contract_hash=c.content_hash(),clause_id=CLAUSE[operator],
                            operator=operator,assumption='control')
        assert discriminate(c,m,pool,history_budget=8,operation_budget=96,declared_pool_size=len(pool)).status==status


def test_v2a_negative_control_and_versioned_terminal_property():
    contract=TransitionContract.model_validate_json((ROOT/'examples/approved_contract.json').read_text())
    plan=next(x for x in synthesize(contract) if x.obligation_id.endswith(':rejected'))
    old=run_world(contract,plan,candidate='reopen_rejected',reference_fault='REOPEN_REJECTED_OUTPUT')
    assert old.classification=='BOUNDED_AGREEMENT' and not old.candidate_violations
    faulty=RefundService(contract,fault='reopen_rejected')
    try:observed=tuple(faulty.execute(op) for op in plan.operations)
    finally:faulty.db.close()
    reference=ReferenceModel(contract);correct=tuple(reference.apply(op) for op in plan.operations)
    assert check_refund_v2(contract,plan.operations,observed).violations==('REJECTED_TERMINAL',)
    assert check_refund_v2(contract,plan.operations,correct).status=='SATISFIED'
    pre_rejection=check_refund_v2(contract,plan.operations[:2],correct[:2])
    assert pre_rejection.status=='SATISFIED'  # legitimate PENDING -> REJECTED


def test_frozen_result_preservation_and_corrected_accounting():
    protocol=ROOT/'docs/V2B_FROZEN_PROTOCOL.json'
    assert sha256(protocol.read_bytes()).hexdigest()=='21ad72d582655e17a16c8184ccf16aadca93a2ede77016ed008d9b60c19c8c57'
    original=ROOT/'benchmarks/raw/v2b_corrected_first_evaluation.json'
    assert sha256(original.read_bytes()).hexdigest()=='f79030c39ba08d3ab766c9597fd4b3024fe4a2ee7ef8486243896c1f4b0e1cd7'
    result=run();old=json.loads(original.read_text())
    assert len(result['worlds'])==38 and json.loads(json.dumps(result['worlds']))==old['worlds']
    assert json.loads(json.dumps(result['mutations']))==old['mutations'] and len(result['mutations'])==216
    assert len(result['replays'])==20 and all(x['confirmed'] and x['executions']==2 for x in result['replays'])
    assert sum(x['candidate_operations'] for x in result['replays'])==180
    assert result['scope']=='UNSIGNED_V2B_EXPERIMENT'


def test_exploratory_compound_history_is_separate_and_replayable():
    from backend.app.experimental.cross_domain.compound import partial_retry_cancel
    from scripts.v2b_exploratory_compound import run as compound_run
    c=InventoryContract();plan=partial_retry_cancel(c,8)
    assert len(plan.operations)==7
    correct=run_inventory(c,plan)
    final=correct['actual'][-1]
    assert correct['classification']=='BOUNDED_AGREEMENT'
    assert (final['stock'][0]['on_hand'],final['stock'][0]['available'],final['stock'][0]['shipped'])==(4,4,4)
    assert final['reservations'][0]['status']=='CANCELLED'
    result=compound_run()
    assert result['status']=='POST_OUTCOME_EXPLORATORY' and len(result['rows'])==6
    assert all(x['actual']==x['expected'] and x['replay_confirmed'] for x in result['rows'])
    assert sha256((ROOT/'benchmarks/raw/v2b_exploratory_compound.json').read_bytes()).hexdigest()=='e2d2155b3b2a6d803c3d7c728021d4151f60759ad73a649a49fed3cdf7882021'
