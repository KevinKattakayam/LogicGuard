"""Post-outcome exploratory V2-A sensitivity; separate from frozen primary results."""
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import json
import resource

from backend.app.contracts.models import TransitionContract
from backend.app.demo.service import RefundService
from backend.app.reference.model import ReferenceModel
from backend.app.planner.synthesis import synthesize
from backend.app.experimental.oracle_assurance.properties import check_properties
from backend.app.experimental.oracle_assurance.worlds import run_world
from backend.app.experimental.oracle_assurance.mutations import shared_pool,select,discriminate
from scripts.v2a_oracle_experiment import _contract,_mutation,OPERATORS,FROZEN_SHA256

AMENDMENT_SHA256='2eb03059dbde7999fdd6a9bd4077a72f5d7ddad0bf7d42c11bf7542797ff2f14'

def run():
    root=Path(__file__).resolve().parents[1]
    amendment=(root/'docs/V2A_PROTOCOL_AMENDMENT_V1.json').read_bytes()
    if sha256(amendment).hexdigest()!=AMENDMENT_SHA256:
        raise ValueError('exploratory amendment hash differs')
    original=(root/'docs/V2A_FROZEN_PROTOCOL.json').read_bytes()
    if sha256(original).hexdigest()!=FROZEN_SHA256:
        raise ValueError('original protocol hash differs')
    if sha256((root/'benchmarks/raw/v2a_oracle_assurance.json').read_bytes()).hexdigest()!=json.loads(amendment)['parent_result_sha256']:
        raise ValueError('original raw result identity differs')
    start=perf_counter();cases=[]
    base=TransitionContract.model_validate_json((root/'examples/approved_contract.json').read_text())
    plan=next(p for p in synthesize(base) if p.obligation_id.endswith(':rejected'))
    source=ReferenceModel(base);correct=tuple(source.apply(op) for op in plan.operations)
    faulty=RefundService(base,fault='reopen_rejected')
    try:actual=tuple(faulty.execute(op) for op in plan.operations)
    finally:faulty.db.close()
    report=run_world(base,plan,candidate='reopen_rejected',reference_fault='REOPEN_REJECTED_OUTPUT')
    second=run_world(base,plan,candidate='reopen_rejected',reference_fault='REOPEN_REJECTED_OUTPUT')
    terminal={'id':'shared_rejected_terminal','classification':report.classification,
        'reference_candidate_agree_after_controlled_output_fault':not report.differential_indices,
        'correct_reference_final_status':correct[-1].records[0].status.value,
        'faulty_candidate_final_status':actual[-1].records[0].status.value,
        'rejected_terminal_invariant_expected':True,
        'frozen_property_assessment':asdict(check_properties(base,plan.operations,actual)),
        'fresh_replay_same_classification':second.classification==report.classification,
        'attempted_candidate_operations':len(plan.operations)*2,
        'limitation':'authored target fault plus output-level reference mutation; not a production ReferenceModel source defect'}
    protocol=json.loads(original)
    for spec in protocol['configurations']:
        if spec['id'] not in ('dev_base','heldout_numeric'):continue
        contract=_contract(root,spec);pool=shared_pool(contract)
        total=sum(len(p.operations) for p in pool)
        for operator in OPERATORS:
            if operator in ('REQUIRED_INVARIANT_OMISSION','UNSUPPORTED_OWNERSHIP_CLAUSE'):continue
            mutation=_mutation(contract,operator)
            for method in protocol['selection']['methods']:
                for seed in (protocol['selection']['seeds'] if method=='seeded_random_without_replacement' else [0]):
                    result=discriminate(contract,mutation,select(pool,mutation,method,seed),
                        history_budget=len(pool),operation_budget=total,declared_pool_size=len(pool))
                    cases.append({'configuration':spec['id'],'operator':operator,'method':method,'seed':seed,
                        'pool_size':len(pool),'operation_budget':total,**asdict(result)})
    return {'schema_version':1,'status':'POST_OUTCOME_EXPLORATORY','amendment_sha256':AMENDMENT_SHA256,
        'parent_protocol_sha256':FROZEN_SHA256,'terminal_negative_control':terminal,
        'full_pool_sensitivity':cases,'elapsed_seconds':perf_counter()-start,
        'peak_rss_bytes_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}

if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
