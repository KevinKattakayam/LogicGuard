"""Draft inventory specification alternatives; no authority or executable configuration."""
from __future__ import annotations
from dataclasses import dataclass
import random
from typing import Literal
from backend.app.contracts.models import StrictModel
from .models import InventoryContract
from .reference import InventoryReference
from .planning import InventoryPlan

Operator=Literal['RELEASE_ORIGINAL','PERMIT_EXCESS_FULFILMENT','REMOVE_PRODUCT_ISOLATION',
    'REMOVE_OWNER_ISOLATION','PERMIT_DUPLICATE_SHIPMENT','REOPEN_COMPLETED',
    'REMOVE_REQUIRED_CONSERVATION','POLICY_VERSION_SCOPE']

CLAUSE={
 'RELEASE_ORIGINAL':'PARTIAL_RELEASE','PERMIT_EXCESS_FULFILMENT':'FULFILMENT_BOUND',
 'REMOVE_PRODUCT_ISOLATION':'PRODUCT_ISOLATION','REMOVE_OWNER_ISOLATION':'OWNER_ISOLATION',
 'PERMIT_DUPLICATE_SHIPMENT':'SHIPMENT_RETRY','REOPEN_COMPLETED':'TERMINAL_PRESERVATION',
 'REMOVE_REQUIRED_CONSERVATION':'PHYSICAL_CONSERVATION','POLICY_VERSION_SCOPE':'UNSUPPORTED_POLICY',
}

class InventoryMutation(StrictModel):
    schema_version: Literal[1]=1
    mutation_id: str
    original_contract_hash: str
    clause_id: str
    operator: Operator
    provenance: Literal['AUTHOR_CONTROLLED']='AUTHOR_CONTROLLED'
    assumption: str

@dataclass(frozen=True)
class MutationResult:
    status: str
    histories: int
    operations: int
    first_witness: str | None
    first_index: int | None
    complete_declared_pool: bool
    reason: str


def discriminate(contract: InventoryContract, mutation: InventoryMutation, plans: tuple[InventoryPlan,...],
                 *, history_budget: int,operation_budget: int,declared_pool_size: int) -> MutationResult:
    if mutation.original_contract_hash!=contract.content_hash() or CLAUSE[mutation.operator]!=mutation.clause_id:
        return MutationResult('INVALID_MUTATION',0,0,None,None,False,'identity or clause mismatch')
    if mutation.operator=='REMOVE_REQUIRED_CONSERVATION':
        return MutationResult('INVALID_MUTATION',0,0,None,None,False,'required observation property cannot be removed from approved fragment')
    if mutation.operator=='POLICY_VERSION_SCOPE':
        return MutationResult('UNSUPPORTED_MUTATION',0,0,None,None,False,'inventory contract has no policy versions')
    if history_budget<0 or operation_budget<0 or len(plans)>50:raise ValueError('invalid search budget')
    histories=operations=0
    for plan in plans:
        if histories>=history_budget or operations+len(plan.operations)>operation_budget:break
        left=InventoryReference(contract);right=InventoryReference(contract,mutation.operator)
        histories+=1;operations+=len(plan.operations)
        for i,op in enumerate(plan.operations):
            if left.apply(op)!=right.apply(op):
                return MutationResult('OBSERVABLY_DISTINGUISHED',histories,operations,plan.trace_id,i,False,'typed observation differs')
    complete=histories==declared_pool_size
    return MutationResult('EQUIVALENT_WITHIN_DECLARED_POOL' if complete else 'NOT_DISTINGUISHED_WITHIN_BUDGET',
        histories,operations,None,None,complete,'finite pool exhausted' if complete else 'search budget exhausted')


def select(plans: tuple[InventoryPlan,...],mutation: InventoryMutation,method: str,seed: int):
    if method=='bounded_exhaustive':return tuple(sorted(plans,key=lambda p:p.trace_id))
    if method=='fixed':return plans
    if method=='random':
        chosen=list(plans);random.Random(seed).shuffle(chosen);return tuple(chosen)
    if method=='obligation_directed':
        return tuple(sorted(plans,key=lambda p:(p.obligation_id!=mutation.clause_id,p.trace_id)))
    raise ValueError('unknown selector')
