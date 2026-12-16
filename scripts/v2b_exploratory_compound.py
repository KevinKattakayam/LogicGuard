"""Amendment V3 follow-up; never counted in frozen V2-B comparison."""
from pathlib import Path
from hashlib import sha256
from time import perf_counter
import json,resource
from backend.app.experimental.cross_domain.models import InventoryContract
from backend.app.experimental.cross_domain.compound import partial_retry_cancel
from backend.app.experimental.cross_domain.reference import InventoryReference
from backend.app.experimental.cross_domain.runner import run_inventory,replay_inventory

ROOT=Path(__file__).resolve().parents[1]

def run():
    p=ROOT/'docs/V2B_PROTOCOL_AMENDMENT_V3.json';raw=p.read_bytes();digest=sha256(raw).hexdigest()
    if digest!=(ROOT/'docs/V2B_PROTOCOL_AMENDMENT_V3.sha256').read_text().split()[0]:
        raise ValueError('amendment identity mismatch')
    config=json.loads(raw);start=perf_counter();rows=[]
    c=InventoryContract()
    for item in config['configurations']:
        plan=partial_retry_cancel(c,item['q'])
        model=InventoryReference(c)
        setup=tuple(model.apply(op) for op in plan.operations)
        if not all(x.accepted for x in setup):raise ValueError('compound witness not reachable')
        for world in config['candidate_worlds']:
            fault=None if world['candidate']=='correct' else world['candidate']
            report=run_inventory(c,plan,target_fault=fault)
            replay=replay_inventory(c,plan,target_fault=fault,original=report,attempts=config['replay_attempts'])
            rows.append({'configuration':item['id'],'candidate':world['candidate'],
                         'expected':world['expected'],'actual':report['classification'],
                         'witness_id':plan.trace_id,'operations':report['operations'],
                         'reference_final':report['expected'][-1],'candidate_final':report['actual'][-1],
                         'candidate_properties':report['candidate_properties'],
                         'replay_confirmed':replay['confirmed'],'replay_candidate_operations':replay['candidate_operations']})
    return {'schema_version':1,'status':'POST_OUTCOME_EXPLORATORY','amendment_sha256':digest,
            'parent_enriched_result_sha256':config['enriched_result_sha256'],
            'rows':rows,'elapsed_seconds':perf_counter()-start,
            'peak_rss_bytes_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}

if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
