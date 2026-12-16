"""Frozen offline corrective-variant study; no generated code or network access."""
from hashlib import sha256
import json
from pathlib import Path
import resource
from time import perf_counter
from backend.app.contracts.models import TransitionContract
from backend.app.experimental.external_adapter.adapter import AdapterConfig
from backend.app.experimental.external_adapter.correction import (
    ORIGINALS,CANDIDATES,identity,original_evidence,hypothesis,scenario_sets,validate_candidate)

PROTOCOL_SHA='1b4807e3d41363a6b6e962bdca4ca2cf07fe3e45c7ed173c8e5056ef392235b3'
AMENDMENT_SHA='dcbf2323166ff8b711e57d2b24ae33155b4f43f094e196f74a8de250e2d64a2d'
CONTRACT_FILE_SHA='0e07210d40182a8ece383b5565be7f77ccfc83835e557bc3a7fdc3c3f77ead67'

def _hash(path):return sha256(Path(path).read_bytes()).hexdigest()

def evaluate():
    for path,digest in (('benchmarks/PHASE13_PROTOCOL.md',PROTOCOL_SHA),
                        ('benchmarks/PHASE13_AMENDMENT_V1.md',AMENDMENT_SHA),
                        ('examples/approved_contract.json',CONTRACT_FILE_SHA)):
        if _hash(path)!=digest:raise ValueError('frozen input changed: '+path)
    start=perf_counter()
    contract=TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())
    target_hash=_hash('backend/app/experimental/external_adapter/target.py')
    config=AdapterConfig(contract_hash=contract.authority_hash(),target_build_sha256=target_hash)
    originals=[];rows=[]
    for fault in ORIGINALS:
        plan,original,confirmation=original_evidence(contract,config,fault)
        i=original.first_discrepancy_index
        originals.append({'fault':fault,'candidate_identity':identity(contract.authority_hash(),target_hash,fault),
            'witness_id':plan.trace_id,'obligation_id':plan.obligation_id,
            'original_status':original.status,'original_replay':confirmation.status,
            'operations_in_original_and_replay':original.operations_attempted+
                sum(x.operations_attempted for x in confirmation.attempts),
            'mismatch_index':i,'expected':original.expected[i].model_dump(mode='json'),
            'actual':original.actual[i].model_dump(mode='json'),
            'final_expected':original.expected[-1].model_dump(mode='json'),
            'final_actual':{'policy':original.final_state[0],
                'records':[r.model_dump(mode='json') for r in original.final_state[1]],
                'ledger':original.final_state[2]}})
        plans_by_strategy=scenario_sets(contract,fault)
        for mode in CANDIDATES[fault]:
            record=hypothesis(contract,config,fault,mode,original)
            for strategy,plans in plans_by_strategy.items():
                result=validate_candidate(contract,config,record,plans,strategy)
                rows.append({'original_fault':fault,'candidate_mode':mode,
                    'candidate_identity':record.candidate_identity,'hypothesis':record.model_dump(mode='json'),
                    'strategy':strategy,'declared_pool':len(plans),'decision':result.decision,
                    'original_witness_status':result.original_witness_status,
                    'original_replay_statuses':result.original_replay_statuses,
                    'tested':result.tested,'unresolved':result.unresolved,
                    'traces':result.traces,'operations':result.operations,
                    'replay_operations':result.replay_operations,
                    'request_count':result.request_count,
                    'request_seconds_including_target':result.request_seconds,
                    'total_seconds':result.seconds,'human_review_required':True,
                    'signed_release_authority':False})
    return {'schema_version':1,'experimental_scope':'CORRECTIVE_RECOMMENDATION_EXPERIMENT_V1',
        'signed_release_authority':False,'protocol_sha256':PROTOCOL_SHA,
        'amendment_sha256':AMENDMENT_SHA,'contract_file_sha256':CONTRACT_FILE_SHA,
        'contract_hash':contract.authority_hash(),'target_source_sha256':target_hash,
        'adapter_config_hash':config.content_hash(),'original_defects':originals,
        'rows':rows,'elapsed_seconds':perf_counter()-start,
        'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'environment':'IN_PROCESS_ASGI_NO_SOCKET'}

if __name__=='__main__':print(json.dumps(evaluate(),indent=2,sort_keys=True))
