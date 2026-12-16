"""Shared bounded trace comparison; execution bindings remain explicit per domain."""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Callable,TypeVar
from .models import InventoryContract,InventoryOperation
from .reference import InventoryReference
from .target import InventoryTarget
from .properties import check_inventory
from .planning import InventoryPlan

O=TypeVar('O');V=TypeVar('V')

@dataclass(frozen=True)
class TraceComparison:
    expected: tuple
    actual: tuple
    differential_indices: tuple[int,...]


def compare_trace(operations: tuple[O,...], reference_step: Callable[[O],V], target_step: Callable[[O],V],
                  *, max_operations: int) -> TraceComparison:
    if not operations or len(operations)>max_operations or len({x.operation_id for x in operations})!=len(operations):
        raise ValueError('empty, over-bound or duplicate-operation trace')
    expected=tuple(reference_step(op) for op in operations)
    actual=tuple(target_step(op) for op in operations)
    return TraceComparison(expected,actual,tuple(i for i,(a,b) in enumerate(zip(expected,actual)) if a!=b))


def run_inventory(contract: InventoryContract, plan: InventoryPlan, *, target_fault: str | None=None,
                  reference_fault: str | None=None, observation_fault: str | None=None) -> dict:
    if observation_fault not in (None,'DROP_FINAL_STOCK'):raise ValueError('unsupported observation mutation')
    reference=InventoryReference(contract,reference_fault);target=InventoryTarget(contract,target_fault)
    try:
        result=compare_trace(plan.operations,reference.apply,target.execute,max_operations=contract.max_operations)
        raw=result.actual
        if observation_fault=='DROP_FINAL_STOCK':
            actual=raw[:-1]+(raw[-1].model_copy(update={'stock':()}),)
        else:actual=raw
        # The independent direct SQL channel is used only for the explicit
        # normalization-fault world, and never substitutes for required observations.
        sql_stock=tuple(tuple(x) for x in target.db.execute(
            'SELECT product,on_hand,available,received,shipped FROM stock ORDER BY product'))
    finally:target.close()
    ep=check_inventory(contract,plan.operations,result.expected)
    cp=check_inventory(contract,plan.operations,actual)
    diffs=tuple(i for i,(a,b) in enumerate(zip(result.expected,actual)) if a!=b)
    raw_stock=tuple((s.product,s.on_hand,s.available,s.received,s.shipped) for s in raw[-1].stock)
    observation_conflict=observation_fault is not None and raw_stock==sql_stock and not actual[-1].stock
    if cp.status=='UNRESOLVED' or ep.status=='UNRESOLVED':
        classification='OBSERVATION_CONFLICT' if observation_conflict else 'UNRESOLVED'
    elif ep.violations and cp.violations and set(ep.violations)&set(cp.violations):
        classification='SHARED_SEMANTIC_VIOLATION'
    elif diffs and cp.violations and not ep.violations:classification='APPLICATION_DISCREPANCY'
    elif diffs and ep.violations and not cp.violations:classification='REFERENCE_DISAGREEMENT'
    elif diffs:classification='UNRESOLVED_DISAGREEMENT'
    elif ep.violations or cp.violations:classification='UNRESOLVED'
    else:classification='BOUNDED_AGREEMENT'
    module=Path(__file__).parent
    return dict(schema_version=1,scope='UNSIGNED_EXPERIMENT_ONLY',domain='inventory',
        contract_hash=contract.content_hash(),obligation_id=plan.obligation_id,witness_id=plan.trace_id,
        reference_id='InventoryReference.v1:'+str(reference_fault),target_id='InventoryTarget.sqlite.v1:'+str(target_fault),
        property_id=sha256((module/'properties.py').read_bytes()).hexdigest(),
        observation_id='InventoryObservation.v1:'+str(observation_fault),
        operations=[x.model_dump(mode='json') for x in plan.operations],
        expected=[x.model_dump(mode='json') for x in result.expected],
        actual=[x.model_dump(mode='json') for x in actual],
        differential_indices=diffs,reference_properties=ep.__dict__,candidate_properties=cp.__dict__,
        raw_sql_final_stock=sql_stock,classification=classification,human_review_required=True,
        assumptions=('author-declared synthetic inventory contract','atomic local SQLite observations'))


def replay_inventory(contract,plan,*,target_fault=None,reference_fault=None,observation_fault=None,attempts=2,original=None):
    if not (1<=attempts<=3):raise ValueError('replay bound')
    first=original if original is not None else run_inventory(contract,plan,target_fault=target_fault,reference_fault=reference_fault,
                        observation_fault=observation_fault)
    if first['witness_id']!=plan.trace_id or first['contract_hash']!=contract.content_hash():
        raise ValueError('replay identity mismatch')
    more=[run_inventory(contract,plan,target_fault=target_fault,reference_fault=reference_fault,
                        observation_fault=observation_fault) for _ in range(attempts)]
    effect=lambda x:(x['classification'],x['differential_indices'],x['reference_properties']['violations'],
                     x['candidate_properties']['violations'],x['actual'][-1],x['raw_sql_final_stock'])
    return dict(original=first,attempts=attempts,executions=attempts+(0 if original is not None else 1),
                candidate_operations=(attempts+(0 if original is not None else 1))*len(plan.operations),
                confirmed=all(effect(x)==effect(first) for x in more),
                repeat_results=[effect(x)==effect(first) for x in more])
