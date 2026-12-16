"""Frozen, unsigned four-world relational contract-delta evaluation."""
from __future__ import annotations
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import json,random,resource
from backend.app.experimental.contract_delta.witnesses import refund_contract_pair,inventory_contract_pair
from backend.app.experimental.contract_delta.runner import run_case,verify_evidence,seal_evidence

ROOT=Path(__file__).resolve().parents[1]
PINS={
 'docs/V2C_FROZEN_PROTOCOL.json':'f80ba64f8c2021952bb299fe52ca7e059cbfd2c3f48fa831efc3e1ec0d54eaec',
 'docs/V2C_PROTOCOL_AMENDMENT_V1.json':'64665f52baab61ae61a860f3a6f1fd15377802c2a97bbb2a7eb54a4d1c7b5570',
 'docs/V2C_PROTOCOL_AMENDMENT_V2.json':'',
}

def _read():
    for file,digest in PINS.items():
        if not digest:digest=(ROOT/(file.replace('.json','.sha256'))).read_text().split()[0]
        if sha256((ROOT/file).read_bytes()).hexdigest()!=digest:raise ValueError('frozen protocol identity mismatch: '+file)
    main=json.loads((ROOT/'docs/V2C_FROZEN_PROTOCOL.json').read_text())
    a=json.loads((ROOT/'docs/V2C_PROTOCOL_AMENDMENT_V1.json').read_text())
    selection=json.loads((ROOT/'docs/V2C_PROTOCOL_AMENDMENT_V2.json').read_text())
    return main,main['case_matrix']+a['additional_case_matrix'],selection


def ordered(plans,method,seed):
    items=list(plans.values())
    if method=='fixed':return items
    if method=='seeded_random':random.Random(seed).shuffle(items);return items
    if method=='bounded_exhaustive':return sorted(items,key=lambda p:p.declaration.witness_id)
    ranks={'obligation_directed':{'INTERACTION':0,'NEGATIVE':1,'CHANGE':2,'PRESERVATION':3,'ORACLE_AUDIT':4},
           'delta_directed':{'CHANGE':0,'INTERACTION':1,'NEGATIVE':2,'PRESERVATION':3,'ORACLE_AUDIT':4}}
    if method in ranks:return sorted(items,key=lambda p:(ranks[method][p.declaration.family],p.declaration.witness_id))
    raise ValueError('unknown selector')


def run():
    main,cases,selection=_read();start=perf_counter()
    case_rows=[];replays=[];selectors=[];config_ids=[]
    costs={'primary_execution_seconds':0.0,'replay_seconds':0.0,'selector_planning_seconds':0.0,'selector_execution_seconds':0.0}
    for domain,configs in (('refund',main['refund_pairs']),('inventory',main['inventory_pairs'])):
        for config in configs:
            config_ids.append(config['id'])
            if domain=='refund':previous,updated,delta,plans=refund_contract_pair(config);extra={}
            else:base,previous,updated,delta,plans=inventory_contract_pair(config);extra={'inventory_contract':base}
            for case in cases:
                if case['domain']!=domain:continue
                plan=plans[case['witness']]
                t=perf_counter();result=run_case(case,delta,previous,updated,plan,**extra)
                costs['primary_execution_seconds']+=perf_counter()-t
                result['configuration']=config['id'];result['partition']=config['partition']
                result['expected_findings']=case['expected_findings']
                # Seal only after configuration and expected-case metadata are attached.
                result=seal_evidence(result)
                case_rows.append(result)
                t=perf_counter();again=[run_case(case,delta,previous,updated,plan,**extra)
                                       for _ in range(main['replay_attempts'])]
                costs['replay_seconds']+=perf_counter()-t
                effect=lambda x:(x['findings'],x['previous_discrepancy_indices'],x['updated_discrepancy_indices'],
                                 x['reference_change_indices'],x['target_change_indices'],
                                 x['worlds']['updated_target'][-1],x['properties_v2']['updated_target']['violations'])
                replays.append({'configuration':config['id'],'case_id':case['id'],'witness_id':plan.declaration.witness_id,
                    'attempts':len(again),'confirmed':all(effect(x)==effect(result) for x in again),
                    'candidate_operations':2*len(plan.operations)*len(again),
                    'reference_operations':2*len(plan.operations)*len(again)})
            for case in cases:
                if case['id'] not in selection['comparison_cases'] or case['domain']!=domain:continue
                for method in main['selectors']:
                    for seed in (main['seeds'] if method=='seeded_random' else [0]):
                        t=perf_counter();population=ordered(plans,method,seed)
                        costs['selector_planning_seconds']+=perf_counter()-t
                        for budget in main['history_budgets']:
                            histories=reference_ops=candidate_ops=0;found=False;first=None
                            t=perf_counter()
                            for plan in population[:budget]:
                                row=run_case(case,delta,previous,updated,plan,**extra)
                                histories+=1;reference_ops+=2*len(plan.operations);candidate_ops+=2*len(plan.operations)
                                if any(x in row['findings'] for x in case['expected_findings']):
                                    found=True;first=plan.declaration.witness_id;break
                            costs['selector_execution_seconds']+=perf_counter()-t
                            selectors.append({'configuration':config['id'],'partition':config['partition'],
                                'case_id':case['id'],'method':method,'seed':seed,'history_budget':budget,
                                'histories_executed':histories,'reference_operations':reference_ops,
                                'candidate_operations':candidate_ops,'finding_detected':found,'first_witness':first})
    component_hashes={name:sha256((ROOT/path).read_bytes()).hexdigest() for name,path in {
      'delta_models':'backend/app/experimental/contract_delta/models.py',
      'delta_witnesses':'backend/app/experimental/contract_delta/witnesses.py',
      'delta_runner':'backend/app/experimental/contract_delta/runner.py',
      'temporal_property':'backend/app/experimental/contract_delta/temporal.py',
      'inventory_reference':'backend/app/experimental/cross_domain/reference.py',
      'inventory_target':'backend/app/experimental/cross_domain/target.py',
      'refund_reference':'backend/app/reference/model.py',
      'refund_target':'backend/app/demo/service.py',
    }.items()}
    correction=ROOT/'docs/V2C_PROTOCOL_AMENDMENT_V3.json'
    correction_sha=sha256(correction.read_bytes()).hexdigest()
    if correction_sha!=(ROOT/'docs/V2C_PROTOCOL_AMENDMENT_V3.sha256').read_text().split()[0]:
        raise ValueError('correctness amendment hash differs')
    return {'schema_version':2,'status':'POST_OUTCOME_CORRECTED_EXPLORATORY',
        'correction_amendment_sha256':correction_sha,
        'original_result_sha256':'45f257d63a0bc7fc0df09386678ba2226fb27381e19b6698855bbee2dae7ff69',
        'scope':'UNSIGNED_V2C_EXPERIMENT','parent_commit':'848127f53d9330b4480227c974ad8e475f697612',
        'protocol_sha256':PINS['docs/V2C_FROZEN_PROTOCOL.json'],
        'amendment_v1_sha256':PINS['docs/V2C_PROTOCOL_AMENDMENT_V1.json'],
        'amendment_v2_sha256':sha256((ROOT/'docs/V2C_PROTOCOL_AMENDMENT_V2.json').read_bytes()).hexdigest(),
        'semantic_spec_sha256':sha256((ROOT/'docs/V2C_PREIMPLEMENTATION_ASSESSMENT.md').read_bytes()).hexdigest(),
        'component_sha256':component_hashes,'configurations':config_ids,'cases':case_rows,
        'replays':replays,'selectors_equal_information':selectors,
        'cost_seconds':costs,'total_seconds':perf_counter()-start,
        'peak_rss_bytes_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        'limitations':['same-author synthetic paired contracts and faults','no independent semantic review',
                       'bounded sequential histories and unsigned evidence only','output-level reference mutation is not a source defect']}

if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
