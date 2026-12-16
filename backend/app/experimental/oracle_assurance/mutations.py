"""Declarative draft-contract mutations and bounded discrimination; no approval path."""
from __future__ import annotations
from dataclasses import dataclass
import json
from typing import Literal
from backend.app.contracts.models import StrictModel, TransitionContract
from backend.app.contracts.validation import diagnose
from backend.app.reference.model import ReferenceModel
from backend.app.planner.synthesis import Plan, synthesize
from backend.app.verification.baselines import all_interior_cuts

Operator = Literal['PENDING_POLICY_SUBSTITUTION','APPROVED_RECHECK_SUBSTITUTION',
 'NEW_APPROVAL_LIMIT_PLUS_ONE','NEW_ACCOUNT_CAP_PLUS_ONE','REQUIRED_INVARIANT_OMISSION',
 'UNSUPPORTED_OWNERSHIP_CLAUSE']

class SpecificationMutation(StrictModel):
    schema_version: Literal[1] = 1
    mutation_id: str
    original_contract_hash: str
    clause_id: str
    operator: Operator
    provenance: Literal['AUTHOR_CONTROLLED'] = 'AUTHOR_CONTROLLED'
    assumption: str

@dataclass(frozen=True)
class MutationConstruction:
    status: str
    contract: TransitionContract | None
    reason: str

@dataclass(frozen=True)
class Discrimination:
    status: str
    mutation_id: str
    histories: int
    operations: int
    first_trace_id: str | None
    first_operation_index: int | None
    exhausted_declared_pool: bool


def construct(contract: TransitionContract, mutation: SpecificationMutation) -> MutationConstruction:
    if mutation.original_contract_hash != contract.authority_hash():
        return MutationConstruction('INVALID_MUTATION',None,'original contract identity mismatch')
    expected_clause = {'PENDING_POLICY_SUBSTITUTION':'pending','APPROVED_RECHECK_SUBSTITUTION':'approved',
        'NEW_APPROVAL_LIMIT_PLUS_ONE':'new_policy.approval_limit_minor',
        'NEW_ACCOUNT_CAP_PLUS_ONE':'new_policy.aggregate_cap_minor',
        'REQUIRED_INVARIANT_OMISSION':'NO_DUPLICATE_PAYOUT',
        'UNSUPPORTED_OWNERSHIP_CLAUSE':'account_ownership'}[mutation.operator]
    if mutation.clause_id != expected_clause:
        return MutationConstruction('INVALID_MUTATION',None,'operator and clause identity mismatch')
    if mutation.operator == 'UNSUPPORTED_OWNERSHIP_CLAUSE':
        return MutationConstruction('UNSUPPORTED_MUTATION',None,'ownership alternatives are outside the contract grammar')
    if mutation.operator == 'PENDING_POLICY_SUBSTITUTION' and contract.rule('pending') == 'CREATION_POLICY':
        return MutationConstruction('INAPPLICABLE_MUTATION',None,'pending already uses creation policy')
    if mutation.operator == 'APPROVED_RECHECK_SUBSTITUTION' and contract.rule('approved') == 'RECHECK_ON_PAYMENT':
        return MutationConstruction('INAPPLICABLE_MUTATION',None,'payment already rechecks active policy')
    data=contract.model_dump(mode='json')
    data['approval']={'status':'DRAFT','approver_id':None,'approved_hash':None}
    if mutation.operator == 'REQUIRED_INVARIANT_OMISSION':
        data['invariants']=[x for x in data['invariants'] if x['rule_id']!='NO_DUPLICATE_PAYOUT']
    elif mutation.operator == 'PENDING_POLICY_SUBSTITUTION':
        next(x for x in data['clauses'] if x['subject']=='pending')['rule']='CREATION_POLICY'
    elif mutation.operator == 'APPROVED_RECHECK_SUBSTITUTION':
        next(x for x in data['clauses'] if x['subject']=='approved')['rule']='RECHECK_ON_PAYMENT'
    elif mutation.operator == 'NEW_APPROVAL_LIMIT_PLUS_ONE':
        data['new_policy']['approval_limit_minor']+=1
    elif mutation.operator == 'NEW_ACCOUNT_CAP_PLUS_ONE':
        data['new_policy']['aggregate_cap_minor']+=1
    mutant=TransitionContract.model_validate_json(json.dumps(data))
    errors=[e.rule_id for e in diagnose(mutant) if e.rule_id not in ('NOT_APPROVED','APPROVAL_IDENTITY')]
    if errors:
        return MutationConstruction('INVALID_MUTATION',None,','.join(sorted(set(errors))))
    return MutationConstruction('READY',mutant,'draft simulation only; original approval remains unchanged')


def shared_pool(contract: TransitionContract) -> tuple[Plan,...]:
    plans=synthesize(contract)
    pool={}
    for plan in plans:
        for item in (plan,)+all_interior_cuts(contract,plan):
            key=tuple((o.kind,o.refund_id,o.account_id,o.amount_minor,o.actor_role) for o in item.operations)
            pool[(key,item.activation_index)]=item
    return tuple(sorted(pool.values(),key=lambda p:(p.trace_id,p.obligation_id)))


def select(pool: tuple[Plan,...], mutation: SpecificationMutation, method: str, seed: int) -> tuple[Plan,...]:
    if method == 'bounded_exhaustive_sorted':return pool
    if method == 'seeded_random_without_replacement':
        import random
        result=list(pool);random.Random(seed).shuffle(result);return tuple(result)
    if method == 'fixed_relevant_plans':
        rank={'pending':0,'prior_approval':1,'retry':2,'aggregate':3}
        return tuple(sorted(pool,key=lambda p:(rank.get(p.obligation_id.rsplit(':',1)[-1],9),p.trace_id)))
    if method == 'contract_directed_clause_rank':
        relevant={'pending':'pending','approved':'prior_approval',
            'new_policy.approval_limit_minor':'pending','new_policy.aggregate_cap_minor':'aggregate'}.get(mutation.clause_id,'')
        return tuple(sorted(pool,key=lambda p:(p.obligation_id.rsplit(':',1)[-1]!=relevant,p.trace_id)))
    raise ValueError('unsupported selector')


def discriminate(original: TransitionContract, mutation: SpecificationMutation,
                 ordered: tuple[Plan,...], *, history_budget: int, operation_budget: int,
                 declared_pool_size: int) -> Discrimination:
    construction=construct(original,mutation)
    if construction.status!='READY':
        return Discrimination(construction.status,mutation.mutation_id,0,0,None,None,False)
    if history_budget<0 or operation_budget<0:raise ValueError('negative budget')
    histories=operations=0
    for plan in ordered:
        if histories>=history_budget or operations+len(plan.operations)>operation_budget:break
        left=ReferenceModel(original);right=ReferenceModel(construction.contract,simulation=True)
        histories+=1;operations+=len(plan.operations)
        for i,op in enumerate(plan.operations):
            if left.apply(op)!=right.apply(op):
                return Discrimination('OBSERVABLY_DISTINGUISHED',mutation.mutation_id,histories,operations,plan.trace_id,i,False)
    complete=histories==declared_pool_size
    return Discrimination('EQUIVALENT_WITHIN_DECLARED_POOL' if complete else 'NOT_DISTINGUISHED_WITHIN_BUDGET',
        mutation.mutation_id,histories,operations,None,None,complete)
