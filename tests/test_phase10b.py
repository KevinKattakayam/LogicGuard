"""Manually reasoned V2 history semantics and independent bounded enumeration."""
from pathlib import Path
import json
from backend.app.contracts.models import TransitionContract,TypedOperation
from backend.app.reference.model import ReferenceModel
from backend.app.experimental.concurrent.models import LogicalClient,OperationInvocation,OperationHistory
from backend.app.experimental.concurrent.v2 import (OperationHistoryV2,ConcurrentOperationV2,
    CompletionV2,LocalResponse,AtomicSnapshot,ClientExecution,QuiescentState,Dependency,from_legacy_harness)
from backend.app.experimental.concurrent.checker import check_history,check_history_data
from backend.app.experimental.concurrent.independent import enumerate_short_history,validate_explanation
from backend.app.experimental.concurrent.synthesis import synthesize_capacity_competition
from backend.app.experimental.concurrent.harness import execute_capacity_history
from backend.app.experimental.concurrent.replay import replay_capacity_history


def contract():
    return TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())


def history(*,late=False,atomic=False,order=(0,1),events=((1,3),(2,4)),client_ids=('a','b')):
    c=contract()
    ops=(TypedOperation(kind='CREATE',operation_id='a',account_id='x',refund_id='r1',amount_minor=1),
         TypedOperation(kind='CREATE',operation_id='b',account_id='y',refund_id='r2',amount_minor=1))
    model=ReferenceModel(c);actual={}
    for i in order:actual[i]=model.apply(ops[i])
    final_op=TypedOperation(kind='OBSERVE',operation_id='final',account_id='x',refund_id='r1')
    final=model.apply(final_op)
    items=[]
    for i,op in enumerate(ops):
        snap=actual[i]
        if late and i==order[0]:
            snap=snap.model_copy(update={'records':final.records,'ledger':final.ledger})
        ident=client_ids[i]
        items.append(ConcurrentOperationV2(client=LogicalClient(client_id=ident),operation=op,
            invocation=OperationInvocation(event_index=events[i][0],operation_id=op.operation_id,client_id=ident),
            completion=CompletionV2(event_index=events[i][1],operation_id=op.operation_id,status='RETURNED',
                local=LocalResponse.from_observation(actual[i]),
                atomic_snapshot=AtomicSnapshot(observation=snap) if atomic else None,
                auxiliary_snapshot=snap if not atomic else None)))
    return c,OperationHistoryV2(history_id='two-creates',candidate_identity='synthetic',
        contract_hash=c.authority_hash(),fixture_id=c.fixture_id,
        clients=tuple(ClientExecution(client_id=x,mode='OVERLAPPING') for x in sorted(set(client_ids))),
        setup=(),setup_observations=(),operations=tuple(items),final_operation=final_op,
        final_state=QuiescentState(observation=final,captured_after_event=5))


def test_late_auxiliary_snapshot_is_excluded_but_atomic_mismatch_is_invalid():
    c,h=history(late=True)
    result=check_history(c,h)
    assert result.status=='VALID_EXPLANATION_FOUND'
    assert result.auxiliary_excluded==('a','b')
    assert validate_explanation(c,h,result.explanation)
    c,atomic=history(late=True,atomic=True)
    assert check_history(c,atomic).status=='NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'


def test_independent_orders_and_tampered_explanation():
    for order in ((0,1),(1,0)):
        c,h=history(order=order)
        primary=check_history(c,h)
        independent=enumerate_short_history(c,h)
        assert primary.status==independent.status=='VALID_EXPLANATION_FOUND'
        assert validate_explanation(c,h,primary.explanation)
        assert not validate_explanation(c,h,('a','a'))
        tampered=h.model_copy(update={'final_state':h.final_state.model_copy(update={
            'observation':h.final_state.observation.model_copy(update={'ledger':(('r1','x',1),)})})})
        assert not validate_explanation(c,tampered,primary.explanation)
        assert check_history(c,tampered).status==enumerate_short_history(c,tampered).status


def test_structure_client_models_and_dependencies():
    c,h=history(client_ids=('one','one'),atomic=True)
    h=h.model_copy(update={'clients':(ClientExecution(client_id='one',mode='SEQUENTIAL'),)})
    assert check_history(c,h).status=='MALFORMED_HISTORY'
    h=h.model_copy(update={'clients':(ClientExecution(client_id='one',mode='OVERLAPPING'),)})
    assert check_history(c,h).status=='VALID_EXPLANATION_FOUND'
    cyclic=h.model_copy(update={'dependencies':(Dependency(before='a',after='b',reason='test'),
        Dependency(before='b',after='a',reason='test'))})
    assert check_history(c,cyclic).status=='MALFORMED_HISTORY'
    dependent=h.model_copy(update={'dependencies':(Dependency(before='b',after='a',reason='client dependency'),)})
    assert check_history(c,dependent).status=='NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'
    assert check_history(c,h.model_copy(update={'final_state':None})).status=='MISSING_REQUIRED_OBSERVATION'
    assert check_history(c,h,max_states=1).status=='UNRESOLVED_BUDGET'
    assert check_history(c,h,max_states=0).status=='MALFORMED_HISTORY'
    assert check_history_data(c,{'schema_version':2,'history_id':'bad'}).status=='MALFORMED_HISTORY'
    assert check_history_data(c,{'schema_version':99}).status=='UNSUPPORTED_SEMANTICS'
    duplicate=h.operations[1].model_copy(update={'operation':h.operations[1].operation.model_copy(update={'operation_id':'a'})})
    assert check_history(c,h.model_copy(update={'operations':(h.operations[0],duplicate)})).status=='MALFORMED_HISTORY'


def test_phase9_control_fault_and_legacy_capture_rule():
    c=contract();scenario=synthesize_capacity_competition(c)
    correct=execute_capacity_history(c,scenario,run_id='v2-correct')
    fault=execute_capacity_history(c,scenario,mutant=True,run_id='v2-fault')
    for legacy,expected in ((correct,'VALID_EXPLANATION_FOUND'),
                            (fault,'NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH')):
        v2=from_legacy_harness(legacy,capture_verified_by_local_harness=True)
        assert check_history(c,v2).status==expected
        assert enumerate_short_history(c,v2).status==expected
    serial=execute_capacity_history(c,scenario,mutant=True,overlap=False,run_id='v2-serial')
    assert check_history(c,from_legacy_harness(serial,capture_verified_by_local_harness=True)).status=='VALID_EXPLANATION_FOUND'
    assert replay_capacity_history(c,scenario,fault,mutant=True).result_reproduced
    unknown=correct.model_copy(update={'candidate_identity':'untrusted-import'})
    try:from_legacy_harness(unknown,capture_verified_by_local_harness=True)
    except ValueError:pass
    else:assert False,'unknown legacy capture provenance accepted'
    try:from_legacy_harness(correct)
    except ValueError:pass
    else:assert False,'importable legacy history silently upgraded'


def test_incomplete_event_pairing_and_real_time_precedence():
    c,h=history(atomic=True)
    timed=h.operations[0].model_copy(update={'completion':h.operations[0].completion.model_copy(
        update={'status':'TIMED_OUT','local':None})})
    assert check_history(c,h.model_copy(update={'operations':(timed,h.operations[1])})).status=='INCOMPLETE_HISTORY'
    bad=h.operations[0].model_copy(update={'completion':h.operations[0].completion.model_copy(
        update={'operation_id':'wrong'})})
    assert check_history(c,h.model_copy(update={'operations':(bad,h.operations[1])})).status=='MALFORMED_HISTORY'
    duplicate_event=h.operations[1].model_copy(update={'invocation':h.operations[1].invocation.model_copy(
        update={'event_index':1})})
    assert check_history(c,h.model_copy(update={'operations':(h.operations[0],duplicate_event)})).status=='MALFORMED_HISTORY'
    # Observed response snapshots require a-before-b, but event times require b-before-a.
    reversed_events=h.operations[0].model_copy(update={'invocation':h.operations[0].invocation.model_copy(
        update={'event_index':3}), 'completion':h.operations[0].completion.model_copy(update={'event_index':4})})
    first=h.operations[1].model_copy(update={'invocation':h.operations[1].invocation.model_copy(
        update={'event_index':1}), 'completion':h.operations[1].completion.model_copy(update={'event_index':2})})
    assert check_history(c,h.model_copy(update={'operations':(reversed_events,first)})).status==\
        'NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'


def test_activation_overlap_uses_one_permitted_policy_order():
    c=contract()
    create=TypedOperation(kind='CREATE',operation_id='create',account_id='x',refund_id='r',amount_minor=750_000)
    approve=TypedOperation(kind='APPROVE',operation_id='approve',account_id='x',refund_id='r',actor_role='approver')
    activate=TypedOperation(kind='ACTIVATE',operation_id='activate',account_id='x',refund_id='policy')
    for order in ((approve,activate),(activate,approve)):
        m=ReferenceModel(c);setup_ob=m.apply(create);actual={op.operation_id:m.apply(op) for op in order}
        final_op=TypedOperation(kind='OBSERVE',operation_id='final',account_id='x',refund_id='r')
        final=m.apply(final_op)
        items=tuple(ConcurrentOperationV2(client=LogicalClient(client_id=f'c{i}'),operation=op,
            invocation=OperationInvocation(event_index=i+1,operation_id=op.operation_id,client_id=f'c{i}'),
            completion=CompletionV2(event_index=i+3,operation_id=op.operation_id,status='RETURNED',
                local=LocalResponse.from_observation(actual[op.operation_id])))
            for i,op in enumerate((approve,activate)))
        h=OperationHistoryV2(history_id='activation',candidate_identity='manual',contract_hash=c.authority_hash(),
            fixture_id=c.fixture_id,clients=(ClientExecution(client_id='c0',mode='SEQUENTIAL'),
                ClientExecution(client_id='c1',mode='SEQUENTIAL')),setup=(create,),setup_observations=(setup_ob,),
            operations=items,final_operation=final_op,
            final_state=QuiescentState(observation=final,captured_after_event=5))
        assert check_history(c,h).status==enumerate_short_history(c,h).status=='VALID_EXPLANATION_FOUND'
        assert actual['approve'].accepted==(order[0]==approve)
        wrong=items[0].completion.local.model_copy(update={'accepted':not actual['approve'].accepted})
        bad=items[0].model_copy(update={'completion':items[0].completion.model_copy(update={'local':wrong})})
        assert check_history(c,h.model_copy(update={'operations':(bad,items[1])})).status==\
            'NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'


def test_bounded_generated_histories_agree_with_permutation_checker():
    cases=0
    for order in ((0,1),(1,0)):
        for atomic in (False,True):
            for change_response in (False,True):
                for change_final in (False,True):
                    c,h=history(order=order,atomic=atomic)
                    if change_response:
                        item=h.operations[0];local=item.completion.local.model_copy(update={'accepted':False})
                        item=item.model_copy(update={'completion':item.completion.model_copy(update={'local':local})})
                        h=h.model_copy(update={'operations':(item,h.operations[1])})
                    if change_final:
                        obs=h.final_state.observation.model_copy(update={'ledger':(('invented','x',1),)})
                        h=h.model_copy(update={'final_state':h.final_state.model_copy(update={'observation':obs})})
                    assert check_history(c,h).status==enumerate_short_history(c,h).status
                    cases+=1
    assert cases==16


def _manual_two_operation_history(c,setup,ops,order):
    model=ReferenceModel(c);setup_obs=tuple(model.apply(x) for x in setup);actual={}
    for i in order:actual[i]=model.apply(ops[i])
    final_op=TypedOperation(kind='OBSERVE',operation_id='final',account_id='a',refund_id=ops[0].refund_id)
    final=model.apply(final_op)
    items=tuple(ConcurrentOperationV2(client=LogicalClient(client_id=f'c{i}'),operation=op,
        invocation=OperationInvocation(event_index=i+1,operation_id=op.operation_id,client_id=f'c{i}'),
        completion=CompletionV2(event_index=i+3,operation_id=op.operation_id,status='RETURNED',
            local=LocalResponse.from_observation(actual[i]))) for i,op in enumerate(ops))
    return OperationHistoryV2(history_id='manual',candidate_identity='manual',contract_hash=c.authority_hash(),
        fixture_id=c.fixture_id,clients=(ClientExecution(client_id='c0',mode='SEQUENTIAL'),
            ClientExecution(client_id='c1',mode='SEQUENTIAL')),setup=setup,setup_observations=setup_obs,
        operations=items,final_operation=final_op,
        final_state=QuiescentState(observation=final,captured_after_event=5))


def test_concurrent_retry_one_settlement_and_duplicate_response_rejection():
    c=contract()
    setup=(TypedOperation(kind='CREATE',operation_id='create',account_id='a',refund_id='r',amount_minor=1),
           TypedOperation(kind='APPROVE',operation_id='approve',account_id='a',refund_id='r',actor_role='approver'))
    ops=(TypedOperation(kind='DISBURSE',operation_id='pay',account_id='a',refund_id='r'),
         TypedOperation(kind='RETRY',operation_id='retry',account_id='a',refund_id='r'))
    for order in ((0,1),(1,0)):
        h=_manual_two_operation_history(c,setup,ops,order)
        assert check_history(c,h).status==enumerate_short_history(c,h).status=='VALID_EXPLANATION_FOUND'
        assert len(h.final_state.observation.ledger)==1
        loser=1-order[0]
        changed=h.operations[loser].completion.local.model_copy(update={'accepted':True,'reason':'PAID'})
        item=h.operations[loser].model_copy(update={'completion':h.operations[loser].completion.model_copy(update={'local':changed})})
        items=list(h.operations);items[loser]=item
        assert check_history(c,h.model_copy(update={'operations':tuple(items)})).status==\
            'NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'


def test_independent_accounts_and_final_account_contamination():
    c=contract()
    setup=(TypedOperation(kind='CREATE',operation_id='ca',account_id='a',refund_id='ra',amount_minor=1),
        TypedOperation(kind='APPROVE',operation_id='aa',account_id='a',refund_id='ra',actor_role='approver'),
        TypedOperation(kind='CREATE',operation_id='cb',account_id='b',refund_id='rb',amount_minor=1),
        TypedOperation(kind='APPROVE',operation_id='ab',account_id='b',refund_id='rb',actor_role='approver'))
    ops=(TypedOperation(kind='DISBURSE',operation_id='pa',account_id='a',refund_id='ra'),
         TypedOperation(kind='DISBURSE',operation_id='pb',account_id='b',refund_id='rb'))
    h=_manual_two_operation_history(c,setup,ops,(1,0))
    assert check_history(c,h).status==enumerate_short_history(c,h).status=='VALID_EXPLANATION_FOUND'
    assert sorted(x[1] for x in h.final_state.observation.ledger)==['a','b']
    wrong=h.final_state.observation.model_copy(update={'ledger':(('ra','a',1),('rb','a',1))})
    bad=h.model_copy(update={'final_state':h.final_state.model_copy(update={'observation':wrong})})
    assert check_history(c,bad).status==enumerate_short_history(c,bad).status==\
        'NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'


def test_historical_phase9_artifact_keeps_legacy_semantics():
    c=contract()
    raw=json.loads(Path('benchmarks/raw/phase9_concurrent_development.json').read_text())
    for candidate,expected in (('correct','VALID_EXPLANATION_FOUND'),
        ('split_check_write_fault','NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH')):
        legacy=OperationHistory.model_validate_json(json.dumps(raw['sample_histories'][candidate]['history']))
        assert check_history(c,legacy).status==expected
        try:from_legacy_harness(legacy)
        except ValueError:pass
        else:assert False,'historical evidence silently upgraded'
