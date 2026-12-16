"""Small reproducible checker-correctness record; not a planner benchmark."""
import json,platform,resource,time
from pathlib import Path
from backend.app.contracts.models import TransitionContract,TypedOperation
from backend.app.reference.model import ReferenceModel
from backend.app.experimental.concurrent.models import LogicalClient,OperationInvocation
from backend.app.experimental.concurrent.v2 import (OperationHistoryV2,ConcurrentOperationV2,
    CompletionV2,LocalResponse,AtomicSnapshot,ClientExecution,QuiescentState,from_legacy_harness)
from backend.app.experimental.concurrent.checker import check_history
from backend.app.experimental.concurrent.independent import enumerate_short_history
from backend.app.experimental.concurrent.synthesis import synthesize_capacity_competition
from backend.app.experimental.concurrent.harness import execute_capacity_history
from backend.app.experimental.concurrent.replay import replay_capacity_history


def record():
    c=TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())
    a=TypedOperation(kind='CREATE',operation_id='a',account_id='x',refund_id='r1',amount_minor=1)
    b=TypedOperation(kind='CREATE',operation_id='b',account_id='y',refund_id='r2',amount_minor=1)
    final_op=TypedOperation(kind='OBSERVE',operation_id='final',account_id='x',refund_id='r1')
    model=ReferenceModel(c);oa=model.apply(a);ob=model.apply(b);final=model.apply(final_op)
    def item(i,op,local,snapshot,atomic):
        ident=f'c{i}'
        return ConcurrentOperationV2(client=LogicalClient(client_id=ident),operation=op,
            invocation=OperationInvocation(event_index=i+1,operation_id=op.operation_id,client_id=ident),
            completion=CompletionV2(event_index=i+3,operation_id=op.operation_id,status='RETURNED',
                local=LocalResponse.from_observation(local),
                atomic_snapshot=AtomicSnapshot(observation=snapshot) if atomic else None,
                auxiliary_snapshot=None if atomic else snapshot))
    def history(late,atomic):
        snapshot=oa.model_copy(update={'records':ob.records,'ledger':ob.ledger}) if late else oa
        return OperationHistoryV2(history_id='late-snapshot',candidate_identity='manual-synthetic',
            contract_hash=c.authority_hash(),fixture_id=c.fixture_id,
            clients=(ClientExecution(client_id='c0',mode='SEQUENTIAL'),
                     ClientExecution(client_id='c1',mode='SEQUENTIAL')),
            setup=(),setup_observations=(),operations=(item(0,a,oa,snapshot,atomic),item(1,b,ob,ob,atomic)),
            final_operation=final_op,final_state=QuiescentState(observation=final,captured_after_event=5))
    scenarios={'atomic_original':history(False,True),'late_auxiliary':history(True,False),
               'late_falsely_atomic':history(True,True)}
    observed={}
    for name,h in scenarios.items():
        t=time.perf_counter();primary=check_history(c,h);primary_seconds=time.perf_counter()-t
        t=time.perf_counter();independent=enumerate_short_history(c,h);independent_seconds=time.perf_counter()-t
        observed[name]={'primary':primary.status,'independent':independent.status,
            'states':primary.states_explored,'primary_seconds':primary_seconds,
            'independent_seconds':independent_seconds}
    scenario=synthesize_capacity_competition(c)
    for name,mutant in (('correct',False),('split_check_write_fault',True)):
        h=execute_capacity_history(c,scenario,mutant=mutant,run_id=f'phase10b-{name}')
        v2=from_legacy_harness(h,capture_verified_by_local_harness=True)
        observed[name]={'primary':check_history(c,v2).status,
                        'independent':enumerate_short_history(c,v2).status,
                        'responses':[x.completion.observation.reason for x in h.operations],
                        'replay_reproduced':replay_capacity_history(c,scenario,h,mutant=True).result_reproduced if mutant else None}
    return {'schema_version':1,'phase':'10B checker correctness','contract_hash':c.authority_hash(),
            'environment':{'python':platform.python_version(),'platform':platform.platform(),
                'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
            'observed':observed,'limitations':'synthetic author-created histories; shared reference-model semantics'}


if __name__=='__main__':
    path=Path('benchmarks/raw/phase10b_validation.json')
    path.write_text(json.dumps(record(),indent=2,sort_keys=True)+'\n')
    print(path)
