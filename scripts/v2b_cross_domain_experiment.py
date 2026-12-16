"""Reproduce frozen, unsigned V2-B synthetic cross-domain experiment offline."""
from __future__ import annotations
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import json,resource
from backend.app.contracts.models import TransitionContract
from backend.app.planner.synthesis import synthesize
from backend.app.demo.service import RefundService
from backend.app.reference.model import ReferenceModel
from backend.app.experimental.oracle_assurance.worlds import run_world
from backend.app.experimental.cross_domain.models import InventoryContract
from backend.app.experimental.cross_domain.planning import inventory_plans,inventory_graph,refund_graph
from backend.app.experimental.cross_domain.runner import run_inventory,replay_inventory,compare_trace
from backend.app.experimental.cross_domain.refund_terminal import check_refund_v2
from backend.app.experimental.cross_domain.mutations import InventoryMutation,CLAUSE,select,discriminate

ROOT=Path(__file__).resolve().parents[1]
FAULT_PLAN={'OVER_RESERVE':'PRODUCT_CAPACITY','RELEASE_ORIGINAL':'PARTIAL_RELEASE',
 'DUPLICATE_RETRY':'SHIPMENT_RETRY','CROSS_PRODUCT_STOCK':'PRODUCT_ISOLATION',
 'SKIP_OWNER':'OWNER_ISOLATION','CONFIRM_BYPASS':'CONFIRM_BEFORE_FULFIL'}

def run():
    raw=(ROOT/'docs/V2B_FROZEN_PROTOCOL.json').read_bytes();digest=sha256(raw).hexdigest()
    pinned=(ROOT/'docs/V2B_FROZEN_PROTOCOL.sha256').read_text().split()[0]
    if digest!=pinned:raise ValueError('frozen protocol hash differs')
    protocol=json.loads(raw);start=perf_counter();sections={}
    refund=TransitionContract.model_validate_json((ROOT/'examples/approved_contract.json').read_text())
    refund_plan=next(p for p in synthesize(refund) if p.obligation_id.endswith(':rejected'))
    original=run_world(refund,refund_plan,candidate='reopen_rejected',reference_fault='REOPEN_REJECTED_OUTPUT')
    target=RefundService(refund,fault='reopen_rejected')
    try:fault_obs=tuple(target.execute(o) for o in refund_plan.operations)
    finally:target.db.close()
    expected_model=ReferenceModel(refund);correct_obs=tuple(expected_model.apply(o) for o in refund_plan.operations)
    sections['refund_terminal']={'original_classification':original.classification,
        'original_property_violations':original.candidate_violations,
        'v2_fault':asdict(check_refund_v2(refund,refund_plan.operations,fault_obs)),
        'v2_correct':asdict(check_refund_v2(refund,refund_plan.operations,correct_obs)),
        'original_v2a_result_sha256':'98dc25feea7a759bf7c939c3f75320bdef8e18bf92841f571019b73078121218',
        'witness_id':refund_plan.trace_id}
    # The same generic trace comparison executes both domain bindings, but
    # each domain retains independent operation/state/observation semantics.
    m=ReferenceModel(refund);s=RefundService(refund)
    try:ref_comp=compare_trace(refund_plan.operations,m.apply,s.execute,max_operations=refund.max_actions)
    finally:s.db.close()
    sections['refund_generic_runner']={'trace_id':refund_plan.trace_id,
        'differential_indices':ref_comp.differential_indices,'operations':len(refund_plan.operations),
        'graph_identity':refund_graph(refund).identity()}
    inventory=InventoryContract();worlds=[];mutation_rows=[];replays=[];graphs=[]
    costs={'controls_seconds':0.0,'faults_seconds':0.0,'mutation_seconds':0.0,'replay_seconds':0.0}
    for config in protocol['inventory_configurations']:
        plans=inventory_plans(inventory,config['p1_receipt'],config['p2_receipt'])
        lookup={p.obligation_id:p for p in plans}
        graph=inventory_graph(plans);graphs.append({'configuration':config['id'],'identity':graph.identity(),
            'nodes':[x.model_dump(mode='json') for x in graph.nodes]})
        for plan in plans:
            t=perf_counter();report=run_inventory(inventory,plan);costs['controls_seconds']+=perf_counter()-t
            worlds.append({'configuration':config['id'],'partition':config['partition'],'world':'CORRECT',**report})
        for fault,name in FAULT_PLAN.items():
            t=perf_counter();report=run_inventory(inventory,lookup[name],target_fault=fault);costs['faults_seconds']+=perf_counter()-t
            worlds.append({'configuration':config['id'],'partition':config['partition'],'world':fault,**report})
            t=perf_counter();replay=replay_inventory(inventory,lookup[name],target_fault=fault,
                attempts=protocol['replay_attempts'],original=report);costs['replay_seconds']+=perf_counter()-t
            replays.append({'configuration':config['id'],'world':fault,'attempts':replay['attempts'],
                            'confirmed':replay['confirmed'],'repeat_results':replay['repeat_results'],
                            'candidate_operations':replay['candidate_operations'],'executions':replay['executions']})
        for name,params in (
            ('REFERENCE_RELEASE',dict(reference_fault='RELEASE_ORIGINAL')),
            ('SHARED_RELEASE',dict(target_fault='RELEASE_ORIGINAL',reference_fault='RELEASE_ORIGINAL')),
            ('OBSERVATION_DROP',dict(observation_fault='DROP_FINAL_STOCK')),
            ('SHARED_CONFIRM_GAP',dict(target_fault='CONFIRM_BYPASS',reference_fault='CONFIRM_BYPASS'))):
            plan=lookup['CONFIRM_BEFORE_FULFIL'] if name=='SHARED_CONFIRM_GAP' else lookup['PARTIAL_RELEASE']
            t=perf_counter();report=run_inventory(inventory,plan,**params);costs['faults_seconds']+=perf_counter()-t
            worlds.append({'configuration':config['id'],'partition':config['partition'],'world':name,**report})
            t=perf_counter();replay=replay_inventory(inventory,plan,attempts=protocol['replay_attempts'],original=report,**params)
            costs['replay_seconds']+=perf_counter()-t
            replays.append({'configuration':config['id'],'world':name,'attempts':replay['attempts'],
                            'confirmed':replay['confirmed'],'repeat_results':replay['repeat_results'],
                            'candidate_operations':replay['candidate_operations'],'executions':replay['executions']})
        t=perf_counter()
        for operator in protocol['specification_mutations']:
            mutation=InventoryMutation(mutation_id=config['id']+':'+operator,
                original_contract_hash=inventory.content_hash(),clause_id=CLAUSE[operator],operator=operator,
                assumption='author-controlled single-clause alternative; never approved')
            for method in protocol['selectors']:
                for seed in (protocol['seeds'] if method=='random' else (0,)):
                    ordered=select(plans,mutation,method,seed)
                    for hb in protocol['history_budgets']:
                        result=discriminate(inventory,mutation,ordered,history_budget=hb,
                            operation_budget=hb*inventory.max_operations,declared_pool_size=len(plans))
                        mutation_rows.append({'configuration':config['id'],'partition':config['partition'],
                            'operator':operator,'method':method,'seed':seed,'history_budget':hb,
                            'operation_budget':hb*inventory.max_operations,**asdict(result)})
        costs['mutation_seconds']+=perf_counter()-t
    amendment=ROOT/'docs/V2B_PROTOCOL_AMENDMENT_V1.json'
    amendment_sha=sha256(amendment.read_bytes()).hexdigest()
    if amendment_sha!=(ROOT/'docs/V2B_PROTOCOL_AMENDMENT_V1.sha256').read_text().split()[0]:
        raise ValueError('amendment hash differs')
    enrichment=ROOT/'docs/V2B_PROTOCOL_AMENDMENT_V2.json'
    enrichment_sha=sha256(enrichment.read_bytes()).hexdigest()
    if enrichment_sha!=(ROOT/'docs/V2B_PROTOCOL_AMENDMENT_V2.sha256').read_text().split()[0]:
        raise ValueError('evidence amendment hash differs')
    component_hashes={name:sha256((ROOT/path).read_bytes()).hexdigest() for name,path in {
        'inventory_reference':'backend/app/experimental/cross_domain/reference.py',
        'inventory_target':'backend/app/experimental/cross_domain/target.py',
        'inventory_properties':'backend/app/experimental/cross_domain/properties.py',
        'inventory_planning':'backend/app/experimental/cross_domain/planning.py',
        'inventory_observation_model':'backend/app/experimental/cross_domain/models.py',
    }.items()}
    return {'schema_version':3,'scope':'UNSIGNED_V2B_EXPERIMENT','protocol_sha256':digest,
        'evidence_status':'POST_OUTCOME_ENRICHED_RERUN','evidence_amendment_sha256':enrichment_sha,
        'semantic_spec_sha256':sha256((ROOT/'docs/V2B_PREIMPLEMENTATION_ASSESSMENT.md').read_bytes()).hexdigest(),
        'component_sha256':component_hashes,'initial_fixture_id':'zero-inventory-v1',
        'status':'POST_OUTCOME_EXPLORATORY_CORRECTION','amendment_sha256':amendment_sha,
        'original_result_sha256':'f79030c39ba08d3ab766c9597fd4b3024fe4a2ee7ef8486243896c1f4b0e1cd7',
        'parent_commit':'e4a4b72c152a85e9870a5fbee54c5af8378cf3cb',
        'inventory_contract_hash':inventory.content_hash(),
        'property_identity_sha256':sha256((ROOT/'backend/app/experimental/cross_domain/properties.py').read_bytes()).hexdigest(),
        'refund':sections,'graphs':graphs,'worlds':worlds,'replays':replays,'mutations':mutation_rows,
        'cost_seconds':costs,'total_seconds':perf_counter()-start,
        'peak_rss_bytes_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        'limitations':['author-created synthetic semantics/faults/held-out values','reference and property share contract interpretation',
                       'bounded sequential histories only','unsigned results cannot authorize V1 release']}

if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
