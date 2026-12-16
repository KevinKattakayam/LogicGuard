"""Deliberately simple permutation oracle for at most four V2 operations."""
from itertools import permutations
from backend.app.reference.model import ReferenceModel
from .checker_v2 import validate_structure
from .models import CheckResult
from .v2 import LocalResponse


def validate_explanation(contract, history, order):
    invalid=validate_structure(contract,history,1000)
    if invalid:return False
    ops={x.operation.operation_id:x for x in history.operations}
    if len(order)!=len(ops) or set(order)!=set(ops):return False
    positions={x:i for i,x in enumerate(order)}
    if any(positions[a.operation.operation_id]>positions[b.operation.operation_id]
           for a in history.operations for b in history.operations
           if a is not b and a.completion.event_index<b.invocation.event_index):return False
    if any(positions[d.before]>positions[d.after] for d in history.dependencies):return False
    model=ReferenceModel(contract)
    try:
        for op,actual in zip(history.setup,history.setup_observations):
            if model.apply(op)!=actual:return False
        for ident in order:
            item=ops[ident];expected=model.apply(item.operation)
            if LocalResponse.from_observation(expected)!=item.completion.local:return False
            if item.completion.atomic_snapshot and item.completion.atomic_snapshot.observation!=expected:return False
        final=model.apply(history.final_operation)
        return final==history.final_state.observation and (history.final_state.used_operation_ids is None or
            set(history.final_state.used_operation_ids)==model.operations)
    except Exception:return False


def enumerate_short_history(contract,history,*,max_orders=24):
    invalid=validate_structure(contract,history,1000)
    if invalid:return invalid
    ids=tuple(x.operation.operation_id for x in history.operations)
    if len(ids)>4:return CheckResult(status='UNRESOLVED_BUDGET',reason='independent permutation bound')
    considered=0
    for order in permutations(ids):
        considered+=1
        if considered>max_orders:return CheckResult(status='UNRESOLVED_BUDGET',reason='permutation budget exhausted')
        if validate_explanation(contract,history,order):
            return CheckResult(status='VALID_EXPLANATION_FOUND',reason='independent permutation explains history',
                               explanation=order,complete_orders_considered=considered)
    return CheckResult(status='NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH',
                       reason='all bounded permutations checked independently',complete_orders_considered=considered)
