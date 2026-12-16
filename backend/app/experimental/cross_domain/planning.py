"""Explicit domain bindings: shared obligation shape, inventory-specific witnesses."""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
from .models import InventoryContract,InventoryOperation,SemanticObligation,ObligationGraph

@dataclass(frozen=True)
class InventoryPlan:
    obligation_id: str
    trace_id: str
    operations: tuple[InventoryOperation,...]
    reason: str


def inventory_plans(contract: InventoryContract, p1_receipt: int, p2_receipt: int) -> tuple[InventoryPlan,...]:
    if not (3<=p1_receipt<=contract.max_quantity and 2<=p2_receipt<=contract.max_quantity):
        raise ValueError('configuration outside declared reachable bounds')
    half=max(1,p1_receipt//2)
    current=[]
    def op(kind,**kwargs):return InventoryOperation(kind=kind,operation_id=f'o{len(current)+1}',**kwargs)
    plans=[]
    def add(name,specs,reason):
        nonlocal current
        current=[]
        for kind,kwargs in specs:current.append(op(kind,**kwargs))
        operations=tuple(current)
        identity=sha256('|'.join(x.canonical() for x in operations).encode()).hexdigest()[:16]
        plans.append(InventoryPlan(name,identity,operations,reason))
    recv=('RECEIVE',dict(product='p1',quantity=p1_receipt))
    reserve=('RESERVE',dict(product='p1',reservation='r1',owner='a1',quantity=p1_receipt))
    confirm=('CONFIRM',dict(reservation='r1',owner='a1'))
    partial=('FULFILL',dict(reservation='r1',owner='a1',shipment='s1',quantity=half))
    add('PRODUCT_CAPACITY',[recv,reserve,('RESERVE',dict(product='p1',reservation='r2',owner='a1',quantity=1))],
        'one product completely reserved; next reservation must fail')
    add('PARTIAL_RELEASE',[recv,reserve,confirm,partial,('CANCEL',dict(reservation='r1',owner='a1')),
        ('OBSERVE',{})],'cancel releases remaining stock without reversing shipment')
    add('SHIPMENT_RETRY',[recv,reserve,confirm,partial,('RETRY',dict(reservation='r1',owner='a1',shipment='s1'))],
        'retry of shipped identifier preserves physical effects')
    add('PRODUCT_ISOLATION',[('RECEIVE',dict(product='p1',quantity=1)),('RECEIVE',dict(product='p2',quantity=p2_receipt)),
        ('RESERVE',dict(product='p1',reservation='r1',owner='a1',quantity=1)),
        ('RESERVE',dict(product='p1',reservation='r2',owner='a2',quantity=1))],
        'stock of p2 does not license a p1 reservation')
    add('OWNER_ISOLATION',[recv,reserve,('CONFIRM',dict(reservation='r1',owner='a2'))],
        'another owner cannot confirm reservation')
    add('CONFIRM_BEFORE_FULFIL',[recv,reserve,('FULFILL',dict(reservation='r1',owner='a1',shipment='s1',quantity=half))],
        'pending reservation cannot ship before confirmation')
    add('FULFILMENT_BOUND',[('RECEIVE',dict(product='p1',quantity=p1_receipt+1)),
        ('RESERVE',dict(product='p1',reservation='r1',owner='a1',quantity=p1_receipt)),confirm,
        ('FULFILL',dict(reservation='r1',owner='a1',shipment='s1',quantity=p1_receipt+1))],
        'shipping cannot exceed reserved quantity even if physical stock exists')
    add('TERMINAL_PRESERVATION',[recv,reserve,confirm,
        ('FULFILL',dict(reservation='r1',owner='a1',shipment='s1',quantity=p1_receipt)),
        ('COMPLETE',dict(reservation='r1',owner='a1')),
        ('COMPLETE',dict(reservation='r1',owner='a1'))],
        'completed reservation cannot complete again')
    add('RELEASE_REMAINING',[recv,reserve,confirm,partial,('RELEASE',dict(reservation='r1',owner='a1'))],
        'explicit release closes a partial reservation without reversing shipment')
    return tuple(plans)


def inventory_graph(plans: tuple[InventoryPlan,...]) -> ObligationGraph:
    clauses={
      'PRODUCT_CAPACITY':('RESERVE',('product_stock','reservation'),'NONNEGATIVE_CAPACITY',('PRODUCT_ISOLATION',)),
      'PARTIAL_RELEASE':('CANCEL',('reservation','product_stock'),'AVAILABLE_RESERVATION_ACCOUNTING',('RELEASE_REMAINING',)),
      'SHIPMENT_RETRY':('RETRY',('shipment','product_stock'),'SHIPMENT_IDEMPOTENCE',('PARTIAL_RELEASE',)),
      'PRODUCT_ISOLATION':('RESERVE',('product_stock',),'NONNEGATIVE_CAPACITY',('PRODUCT_CAPACITY',)),
      'OWNER_ISOLATION':('CONFIRM',('reservation_owner',),'OWNER_ISOLATION',()),
      'CONFIRM_BEFORE_FULFIL':('FULFILL',('reservation_status',),'UNRESOLVED_CONFIRM_GATE',()),
      'FULFILMENT_BOUND':('FULFILL',('reservation_quantity',),'NONNEGATIVE_CAPACITY',()),
      'TERMINAL_PRESERVATION':('COMPLETE',('reservation_status',),'TERMINAL_PRESERVATION',()),
      'RELEASE_REMAINING':('RELEASE',('reservation','product_stock'),'AVAILABLE_RESERVATION_ACCOUNTING',('PARTIAL_RELEASE',)),
    }
    nodes=[]
    for p in plans:
        kind,entities,property_id,related=clauses[p.obligation_id]
        nodes.append(SemanticObligation(domain='inventory',obligation_id=p.obligation_id,
            source_clause='inventory-v1:'+p.obligation_id,operation_types=(kind,),entities=entities,
            preconditions=(p.reason,),postconditions=('approved inventory-v1 effect',),
            observations=('operation_response','quiescent_stock','reservation_state','shipments'),
            dependencies=entities,property_ids=(property_id,),witness_id=p.trace_id,related=related,
            status='EXECUTABLE'))
    return ObligationGraph(nodes=tuple(nodes))


def refund_graph(contract):
    """Bind existing refund plans; never translates inventory rules into refund rules."""
    from backend.app.planner.synthesis import synthesize
    plans=synthesize(contract);nodes=[];seen=set()
    for p in plans:
        if p.obligation_id in seen:continue
        seen.add(p.obligation_id)
        name=p.obligation_id.rsplit(':',1)[-1]
        nodes.append(SemanticObligation(domain='refund',obligation_id=p.obligation_id,
            source_clause='refund-v1:'+name,operation_types=tuple(sorted({x.kind for x in p.operations})),
            entities=('refund','account','policy'),preconditions=(p.reason,),
            postconditions=('approved TransitionContract semantics',),
            observations=('operation_response','records','ledger','provenance'),
            dependencies=('refund','account','policy'),property_ids=(),witness_id=p.trace_id,
            status='EXECUTABLE'))
    return ObligationGraph(nodes=tuple(nodes))
