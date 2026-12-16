"""Small domain-specific paired witness population with explicit numeric construction."""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
import json
from backend.app.contracts.models import TransitionContract,TypedOperation
from backend.app.planner.synthesis import synthesize
from backend.app.experimental.cross_domain.models import InventoryContract,InventoryOperation
from backend.app.experimental.cross_domain.planning import inventory_plans
from backend.app.experimental.cross_domain.compound import partial_retry_cancel
from .models import DeltaWitness,RelationalDelta
from .versions import InventoryVersion

@dataclass(frozen=True)
class PairedPlan:
    declaration: DeltaWitness
    operations: tuple


def _plan(domain,name,family,ops,changed=False,from_index=None):
    identity=sha256('|'.join(x.canonical() for x in ops).encode()).hexdigest()[:16]
    return PairedPlan(DeltaWitness(domain=domain,witness_id=identity,obligation_id=name,family=family,
        operation_ids=tuple(x.operation_id for x in ops),expected_reference_difference=changed,
        allowed_difference_from=from_index),tuple(ops))


def refund_contract_pair(config:dict) -> tuple[TransitionContract,TransitionContract,RelationalDelta,dict[str,PairedPlan]]:
    from pathlib import Path
    base=TransitionContract.model_validate_json((Path(__file__).resolve().parents[4]/'examples/approved_contract.json').read_text())
    def make(version,limit):
        data=base.model_dump(mode='json')
        data['contract_id']='v2c-'+config['id']+'-'+version
        data['old_policy']['version']='origin';data['old_policy']['approval_limit_minor']=config['previous_limit_minor']
        data['new_policy']['version']=version+'-active';data['new_policy']['approval_limit_minor']=limit
        data['old_policy']['aggregate_cap_minor']=data['new_policy']['aggregate_cap_minor']=config['aggregate_cap_minor']
        data['change']={'from_version':'origin','to_version':version+'-active','activation_id':version+'-activation'}
        data['fixture_id']='v2c-'+config['id']+'-empty'
        data['approval']={'status':'DRAFT','approver_id':'v2c-synthetic-author','approved_hash':None}
        draft=TransitionContract.model_validate_json(json.dumps(data))
        data['approval']['status']='APPROVED';data['approval']['approved_hash']=draft.authority_hash()
        return TransitionContract.model_validate_json(json.dumps(data))
    previous=make('previous',config['previous_limit_minor'])
    updated=make('updated',config['updated_limit_minor'])
    delta=RelationalDelta(domain='refund',delta_id='v2c:'+config['id']+':approval-threshold',
        previous_contract_hash=previous.authority_hash(),updated_contract_hash=updated.authority_hash(),
        changed_obligations=('ACTIVE_APPROVAL_BOUND',),
        preserved_obligations=('REJECTED_TERMINAL','NO_DUPLICATE_PAYOUT','ACCOUNT_OWNERSHIP','ACTIVE_CAP'),
        permitted_differences=('approval response/status for pending amount above updated limit and at/below previous limit',),
        forbidden_collateral_effects=('terminal reopening','cross-account approval','historical payout reversal'),
        observation_mapping='REFUND_BUSINESS_V1',initial_correspondence='FOUR_FRESH_EMPTY_REFUND_STATES',
        supported_operation_types=('CREATE','ACTIVATE','APPROVE','REJECT','DISBURSE','RETRY','OBSERVE'))
    change_amount=config['updated_limit_minor']+1
    if not (0<config['updated_limit_minor']<change_amount<=config['previous_limit_minor']):raise ValueError('unreachable threshold change')
    def op(kind,i,refund='r1',account='a1',amount=None,role=None):
        return TypedOperation(kind=kind,operation_id=f'rd-{i}',refund_id=refund,account_id=account,
                              amount_minor=amount,actor_role=role)
    change=(op('CREATE',1,amount=change_amount),op('ACTIVATE',2,refund='sys'),op('APPROVE',3,role='approver'))
    preserved=(op('CREATE',1,amount=config['updated_limit_minor']),op('ACTIVATE',2,refund='sys'),op('APPROVE',3,role='approver'))
    existing={p.obligation_id.rsplit(':',1)[-1]:p for p in synthesize(updated)}
    rejected=existing['rejected'].operations
    prior=existing['prior_approval'].operations
    ownership=next(p.operations for p in synthesize(updated) if p.obligation_id.endswith(':ownership'))
    plans={
      'CHANGE_BOUNDARY':_plan('refund','CHANGE_BOUNDARY','CHANGE',change,True,2),
      'PRESERVED_APPROVAL':_plan('refund','PRESERVED_APPROVAL','PRESERVATION',preserved),
      'TERMINAL_COLLATERAL':_plan('refund','TERMINAL_COLLATERAL','NEGATIVE',rejected),
      'OWNERSHIP_PRESERVED':_plan('refund','OWNERSHIP_PRESERVED','PRESERVATION',ownership),
      'PRIOR_APPROVAL_INTERACTION':_plan('refund','PRIOR_APPROVAL_INTERACTION','INTERACTION',prior),
    }
    return previous,updated,delta,plans


def inventory_contract_pair(config:dict) -> tuple[InventoryContract,InventoryVersion,InventoryVersion,RelationalDelta,dict[str,PairedPlan]]:
    c=InventoryContract();old=InventoryVersion(version_id=config['id']+':full-only',base_contract_hash=c.content_hash(),fulfilment_rule='FULL_ONLY')
    new=InventoryVersion(version_id=config['id']+':partial-allowed',base_contract_hash=c.content_hash(),fulfilment_rule='PARTIAL_ALLOWED')
    delta=RelationalDelta(domain='inventory',delta_id='v2c:'+config['id']+':partial-fulfilment',
        previous_contract_hash=old.content_hash(),updated_contract_hash=new.content_hash(),
        changed_obligations=('PARTIAL_FULFILMENT_ELIGIBILITY',),
        preserved_obligations=('PHYSICAL_CONSERVATION','OWNER_ISOLATION','TEMPORAL_CONFIRM_BEFORE_FULFIL',
                               'SHIPMENT_IDEMPOTENCE','TERMINAL_PRESERVATION'),
        permitted_differences=('partial fulfilment response and consequent stock/reservation/shipment effects',),
        forbidden_collateral_effects=('cross-owner mutation','duplicate shipment','historical stock reversal','unconfirmed shipment'),
        observation_mapping='INVENTORY_BUSINESS_V1',initial_correspondence='FOUR_FRESH_ZERO_STOCK_STATES',
        supported_operation_types=('RECEIVE','RESERVE','CONFIRM','FULFILL','COMPLETE','CANCEL','RELEASE','RETRY','OBSERVE'))
    q=config['receipt'];base={p.obligation_id:p for p in inventory_plans(c,q,max(2,q//2))}
    def op(kind,i,**kwargs):return InventoryOperation(kind=kind,operation_id=f'id-{i}',**kwargs)
    full=(op('RECEIVE',1,product='p1',quantity=q),op('RESERVE',2,product='p1',reservation='r1',owner='a1',quantity=q),
          op('CONFIRM',3,reservation='r1',owner='a1'),op('FULFILL',4,reservation='r1',owner='a1',shipment='s1',quantity=q),
          op('COMPLETE',5,reservation='r1',owner='a1'))
    partial=full[:3]+(op('FULFILL',4,reservation='r1',owner='a1',shipment='s1',quantity=q//2),)
    unconfirmed=full[:2]+(op('FULFILL',3,reservation='r1',owner='a1',shipment='s1',quantity=q//2),)
    cancelled=full[:3]+(op('CANCEL',4,reservation='r1',owner='a1'),op('FULFILL',5,reservation='r1',owner='a1',shipment='s1',quantity=q))
    compound=partial_retry_cancel(c,q).operations
    plans={
      'CHANGE_PARTIAL':_plan('inventory','CHANGE_PARTIAL','CHANGE',partial,True,3),
      'PRESERVED_FULL':_plan('inventory','PRESERVED_FULL','PRESERVATION',full),
      'OWNER_PRESERVED':_plan('inventory','OWNER_PRESERVED','PRESERVATION',base['OWNER_ISOLATION'].operations),
      'UNCONFIRMED_NEGATIVE':_plan('inventory','UNCONFIRMED_NEGATIVE','ORACLE_AUDIT',unconfirmed),
      'PARTIAL_RETRY_CANCEL_INTERACTION':_plan('inventory','PARTIAL_RETRY_CANCEL_INTERACTION','INTERACTION',compound,True,3),
      'CANCEL_PRESERVED':_plan('inventory','CANCEL_PRESERVED','PRESERVATION',cancelled),
    }
    return c,old,new,delta,plans
