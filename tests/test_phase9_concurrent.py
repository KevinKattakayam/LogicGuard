"""Manually reasoned atomic-operation examples for the isolated V2 experiment."""
from pathlib import Path
from itertools import permutations
from backend.app.contracts.models import TransitionContract, TypedOperation
from backend.app.reference.model import ReferenceModel
from backend.app.experimental.concurrent.models import (LogicalClient, OperationInvocation,
    OperationCompletion, ConcurrentOperation, OperationHistory, ExecutionSchedule,
    PolicyActivationEvent)
from backend.app.experimental.concurrent.synthesis import synthesize_capacity_competition, compile_obligations
from backend.app.experimental.concurrent.harness import execute_capacity_history
from backend.app.experimental.concurrent.checker import check_history
from backend.app.experimental.concurrent.replay import replay_capacity_history


def contract():
    return TransitionContract.model_validate_json(Path('examples/approved_contract.json').read_text())


def test_contract_directed_amounts_and_real_sqlite_race():
    c = contract()
    scenario = synthesize_capacity_competition(c)
    assert len(compile_obligations(c)) == 6
    assert scenario.competing is not None
    assert scenario.settled_minor == 1_500_000
    assert scenario.remaining_minor == 500_000
    assert sum(next(r.amount_minor for r in _reference_after(c, scenario.setup).records.values()
                    if r.refund_id == op.refund_id) for op in scenario.competing) > scenario.remaining_minor
    correct = execute_capacity_history(c, scenario, run_id='correct')
    assert max(x.invocation.event_index for x in correct.operations) < min(
        x.completion.event_index for x in correct.operations)
    assert sorted(x.completion.observation.reason for x in correct.operations) == ['AGGREGATE_CAP', 'PAID']
    assert check_history(c, correct).status == 'VALID_EXPLANATION_FOUND'
    fault = execute_capacity_history(c, scenario, mutant=True, run_id='fault')
    assert max(x.invocation.event_index for x in fault.operations) < min(
        x.completion.event_index for x in fault.operations)
    assert [x.completion.observation.reason for x in fault.operations] == ['PAID', 'PAID']
    assert check_history(c, fault).status == 'NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'
    replay = replay_capacity_history(c, scenario, fault, mutant=True)
    assert replay.controlled_sync_reproduced and replay.result_reproduced
    # The injected split read/check/write path is sequentially conforming.
    serial = execute_capacity_history(c, scenario, mutant=True, run_id='serial', overlap=False)
    assert check_history(c, serial).status == 'VALID_EXPLANATION_FOUND'


def _reference_after(c, setup):
    m = ReferenceModel(c)
    for op in setup:
        m.apply(op)
    return m


def _history(c, setup, operations, execution_order, event_pairs, *, final_override=None):
    model = ReferenceModel(c)
    setup_actual = tuple(model.apply(op) for op in setup)
    actual = {}
    for i in execution_order:
        actual[i] = model.apply(operations[i])
    final = TypedOperation(kind='OBSERVE', operation_id='final', account_id='a', refund_id='r')
    final_actual = model.apply(final)
    items = tuple(ConcurrentOperation(client=LogicalClient(client_id=f'c{i}'), operation=op,
        invocation=OperationInvocation(event_index=event_pairs[i][0], operation_id=op.operation_id,
                                       client_id=f'c{i}'),
        completion=OperationCompletion(event_index=event_pairs[i][1], operation_id=op.operation_id,
            status='RETURNED', observation=actual[i])) for i, op in enumerate(operations))
    activation = next((PolicyActivationEvent(operation_id=x.operation_id,
        from_version=c.old_policy.version, to_version=c.new_policy.version,
        activation_id=c.change.activation_id) for x in operations if x.kind == 'ACTIVATE'), None)
    return OperationHistory(history_id='manual', candidate_identity='reference-manual-history',
        contract_hash=c.authority_hash(), fixture_id=c.fixture_id,
        schedule=ExecutionSchedule(schedule_id='manual', client_ids=tuple(f'c{i}' for i in range(len(items)))),
        setup=setup, setup_observations=setup_actual, operations=items,
        final_operation=final, final_observation=final_override or final_actual, activation=activation)


def test_valid_overlap_and_real_time_precedence():
    c = contract()
    ops = (TypedOperation(kind='CREATE', operation_id='a', account_id='a', refund_id='r', amount_minor=1),
           TypedOperation(kind='ACTIVATE', operation_id='b', account_id='a', refund_id='policy'))
    overlap = _history(c, (), ops, (1, 0), ((1, 4), (2, 3)))
    assert check_history(c, overlap).status == 'VALID_EXPLANATION_FOUND'
    # Same responses but CREATE completed before ACTIVATE was invoked: forbidden ordering.
    nonoverlap = overlap.model_copy(update={'operations': (
        overlap.operations[0].model_copy(update={'invocation': OperationInvocation(
            event_index=1, operation_id='a', client_id='c0'), 'completion':
            overlap.operations[0].completion.model_copy(update={'event_index':2})}),
        overlap.operations[1].model_copy(update={'invocation': OperationInvocation(
            event_index=3, operation_id='b', client_id='c1'), 'completion':
            overlap.operations[1].completion.model_copy(update={'event_index':4})}))})
    assert check_history(c, nonoverlap).status == 'NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'


def test_incomplete_budget_wrong_response_and_final_effects():
    c = contract()
    ops = (TypedOperation(kind='CREATE', operation_id='a', account_id='a', refund_id='r', amount_minor=1),
           TypedOperation(kind='ACTIVATE', operation_id='b', account_id='a', refund_id='policy'))
    h = _history(c, (), ops, (0, 1), ((1, 3), (2, 4)))
    assert check_history(c, h, max_states=1).status == 'UNRESOLVED_BUDGET'
    timed = h.operations[0].model_copy(update={'completion':h.operations[0].completion.model_copy(
        update={'status':'TIMED_OUT', 'observation':None})})
    assert check_history(c, h.model_copy(update={'operations':(timed, h.operations[1])})).status == 'INCOMPLETE_HISTORY'
    wrong = h.operations[0].completion.observation.model_copy(update={'accepted':False})
    changed = h.operations[0].model_copy(update={'completion':h.operations[0].completion.model_copy(
        update={'observation':wrong})})
    assert check_history(c, h.model_copy(update={'operations':(changed,h.operations[1])})).status == \
           'NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'
    final = h.final_observation.model_copy(update={'ledger':(('r','a',1),)})
    assert check_history(c, h.model_copy(update={'final_observation':final})).status == \
           'NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH'


def test_checker_matches_independent_two_operation_permutation_oracle():
    c = contract()
    ops = (TypedOperation(kind='CREATE', operation_id='a', account_id='a', refund_id='r', amount_minor=1),
           TypedOperation(kind='ACTIVATE', operation_id='b', account_id='a', refund_id='policy'))
    for actual_order in permutations(range(2)):
        h = _history(c, (), ops, actual_order, ((1, 4), (2, 3)))
        legal = False
        for order in permutations(range(2)):
            model = ReferenceModel(c)
            observations = {i:model.apply(ops[i]) for i in order}
            final = model.apply(h.final_operation)
            if all(observations[i] == h.operations[i].completion.observation for i in range(2)) and \
               final == h.final_observation:
                legal = True
        assert (check_history(c,h).status == 'VALID_EXPLANATION_FOUND') == legal


def test_approval_activation_overlap_and_concurrent_retry():
    c = contract()
    setup = (TypedOperation(kind='CREATE', operation_id='create', account_id='a',
                            refund_id='r', amount_minor=750_000),)
    approve = TypedOperation(kind='APPROVE', operation_id='approve', account_id='a',
                             refund_id='r', actor_role='approver')
    activate = TypedOperation(kind='ACTIVATE', operation_id='activate', account_id='a', refund_id='policy')
    for order in ((0,1),(1,0)):
        h = _history(c, setup, (approve, activate), order, ((1,4),(2,3)))
        assert check_history(c,h).status == 'VALID_EXPLANATION_FOUND'
        assert h.operations[0].completion.observation.accepted == (order == (0,1))
    setup = (TypedOperation(kind='CREATE', operation_id='create2', account_id='a',
                            refund_id='r', amount_minor=1),
             TypedOperation(kind='APPROVE', operation_id='approve2', account_id='a',
                            refund_id='r', actor_role='approver'))
    payment = TypedOperation(kind='DISBURSE', operation_id='pay', account_id='a', refund_id='r')
    retry = TypedOperation(kind='RETRY', operation_id='retry', account_id='a', refund_id='r')
    for order in ((0,1),(1,0)):
        h = _history(c, setup, (payment,retry), order, ((1,4),(2,3)))
        assert check_history(c,h).status == 'VALID_EXPLANATION_FOUND'
        assert sorted(x.completion.observation.reason for x in h.operations) == ['ALREADY_PAID','PAID']


def test_independent_accounts_and_unreachable_numeric_constraint():
    c = contract()
    setup = (TypedOperation(kind='CREATE', operation_id='ca', account_id='a', refund_id='ra', amount_minor=1),
             TypedOperation(kind='APPROVE', operation_id='aa', account_id='a', refund_id='ra', actor_role='approver'),
             TypedOperation(kind='CREATE', operation_id='cb', account_id='b', refund_id='rb', amount_minor=1),
             TypedOperation(kind='APPROVE', operation_id='ab', account_id='b', refund_id='rb', actor_role='approver'))
    ops = (TypedOperation(kind='DISBURSE', operation_id='pa', account_id='a', refund_id='ra'),
           TypedOperation(kind='DISBURSE', operation_id='pb', account_id='b', refund_id='rb'))
    h = _history(c, setup, ops, (1,0), ((1,4),(2,3)))
    assert check_history(c,h).status == 'VALID_EXPLANATION_FOUND'
    assert len(h.final_observation.ledger) == 2
    old = c.old_policy.model_copy(update={'approval_limit_minor':1,'aggregate_cap_minor':1})
    new = c.new_policy.model_copy(update={'approval_limit_minor':1,'aggregate_cap_minor':100})
    c = c.model_copy(update={'old_policy':old,'new_policy':new})
    c = c.model_copy(update={'approval':c.approval.model_copy(update={'approved_hash':c.authority_hash()})})
    scenario = synthesize_capacity_competition(c)
    assert scenario.competing is None
    assert scenario.obligation.applicability == 'UNRESOLVED'


def test_amounts_follow_a_different_approved_policy():
    c = contract()
    old = c.old_policy.model_copy(update={'approval_limit_minor':100,'aggregate_cap_minor':200})
    new = c.new_policy.model_copy(update={'approval_limit_minor':70,'aggregate_cap_minor':150})
    c = c.model_copy(update={'old_policy':old,'new_policy':new})
    c = c.model_copy(update={'approval':c.approval.model_copy(update={'approved_hash':c.authority_hash()})})
    scenario = synthesize_capacity_competition(c)
    assert scenario.settled_minor == 80
    assert scenario.remaining_minor == 70
    assert scenario.competing is not None
    correct = execute_capacity_history(c, scenario, run_id='other-policy')
    assert check_history(c, correct).status == 'VALID_EXPLANATION_FOUND'
