"""Separate bounded specification discrimination; no target execution or release authority."""
from __future__ import annotations
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import json,resource
from backend.app.reference.model import ReferenceModel
from backend.app.experimental.oracle_assurance.mutations import SpecificationMutation,construct
from backend.app.experimental.contract_delta.witnesses import refund_contract_pair,inventory_contract_pair
from backend.app.experimental.contract_delta.versions import VersionedInventoryReference
from scripts.v2c_contract_delta_experiment import ordered

ROOT=Path(__file__).resolve().parents[1]

def run():
    p=ROOT/'docs/V2C_PROTOCOL_AMENDMENT_V4.json';raw=p.read_bytes();digest=sha256(raw).hexdigest()
    if digest!=(ROOT/'docs/V2C_PROTOCOL_AMENDMENT_V4.sha256').read_text().split()[0]:raise ValueError('mutation amendment hash differs')
    protocol=json.loads(raw);main=json.loads((ROOT/'docs/V2C_FROZEN_PROTOCOL.json').read_text())
    start=perf_counter();rows=[];planning=execution=0.0
    for domain,configs in (('refund',main['refund_pairs']),('inventory',main['inventory_pairs'])):
        for config in configs:
            if domain=='refund':previous,updated,delta,plans=refund_contract_pair(config)
            else:base,previous,updated,delta,plans=inventory_contract_pair(config)
            for alternative in protocol['alternatives']:
                if alternative['domain']!=domain:continue
                name=alternative['id'];expected_witness=alternative['expected_distinguishing_witness']
                if domain=='refund':
                    m=SpecificationMutation(mutation_id=name,original_contract_hash=updated.authority_hash(),
                        clause_id='pending',operator='PENDING_POLICY_SUBSTITUTION',
                        assumption='author-controlled draft semantic alternative')
                    built=construct(updated,m)
                    if built.status!='READY':
                        rows.append({'configuration':config['id'],'alternative':name,'status':built.status});continue
                    def pair():return ReferenceModel(updated),ReferenceModel(built.contract,simulation=True)
                    original_identity=updated.authority_hash();alternative_identity=built.contract.authority_hash()
                else:
                    def pair():
                        return VersionedInventoryReference(base,updated),VersionedInventoryReference(
                            base,previous if name=='inventory_full_only_after_change' else updated,
                            None if name=='inventory_full_only_after_change' else 'CONFIRM_BYPASS')
                    original_identity=updated.content_hash()
                    alternative_identity=previous.content_hash() if name=='inventory_full_only_after_change' else 'InventoryReference:CONFIRM_BYPASS'
                for method in protocol['unassisted_methods']+['mutation_assisted']:
                    for seed in (protocol['seeds'] if method=='seeded_random' else (0,)):
                        t=perf_counter()
                        population=([plans[expected_witness]]+[x for k,x in plans.items() if k!=expected_witness]
                                    if method=='mutation_assisted' else ordered(plans,method,seed))
                        planning+=perf_counter()-t
                        for budget in protocol['history_budgets']:
                            histories=operations=0;first=None;first_index=None
                            t=perf_counter()
                            for plan in population[:budget]:
                                left,right=pair();histories+=1;operations+=2*len(plan.operations)
                                for i,op in enumerate(plan.operations):
                                    if left.apply(op)!=right.apply(op):first=plan.declaration.witness_id;first_index=i;break
                                if first:break
                            execution+=perf_counter()-t
                            rows.append({'configuration':config['id'],'partition':config['partition'],
                                'domain':domain,'alternative':name,'source_clause':alternative['source_clause'],
                                'original_identity':original_identity,'alternative_identity':alternative_identity,
                                'method':method,'information_condition':'MUTATION_ASSISTED' if method=='mutation_assisted' else 'EQUAL_INFORMATION',
                                'seed':seed,'history_budget':budget,'histories':histories,'reference_operations':operations,
                                'candidate_operations':0,'status':'OBSERVABLY_DISTINGUISHED' if first else 'NOT_DISTINGUISHED_WITHIN_BUDGET',
                                'first_witness':first,'first_index':first_index})
    return {'schema_version':1,'scope':'UNSIGNED_V2C_SPEC_DISCRIMINATION',
        'amendment_sha256':digest,'rows':rows,'planning_seconds':planning,'reference_execution_seconds':execution,
        'total_seconds':perf_counter()-start,'peak_rss_bytes_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        'limitations':['author-defined alternatives and witness pool','mutation-assisted method sees clause identity',
                       'no candidate execution and no global equivalence result']}

if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
