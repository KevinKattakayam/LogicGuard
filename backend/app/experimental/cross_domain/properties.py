"""Independently coded inventory properties over observed effects; no reference import."""
from __future__ import annotations
from dataclasses import dataclass
from .models import InventoryContract, InventoryOperation, InventoryObservation

@dataclass(frozen=True)
class PropertyResult:
    status: str
    violations: tuple[str,...]
    checked: int
    unresolved: tuple[str,...] = ()

PROPERTY_SOURCE={
 'PHYSICAL_CONSERVATION':'received - shipped = on_hand, with no returns, losses or adjustments',
 'AVAILABLE_RESERVATION_ACCOUNTING':'available = on_hand - outstanding reservation quantities',
 'NONNEGATIVE_CAPACITY':'stock and outstanding quantities cannot be negative',
 'SHIPMENT_IDEMPOTENCE':'each shipment id contributes one immutable physical effect',
 'OWNER_ISOLATION':'only the reservation owner may mutate it',
 'TERMINAL_PRESERVATION':'completed and cancelled reservations cannot reopen',
}

def check_inventory(contract: InventoryContract, ops: tuple[InventoryOperation,...],
                    observations: tuple[InventoryObservation,...]) -> PropertyResult:
    if not ops or len(ops)!=len(observations) or len(ops)>contract.max_operations:
        return PropertyResult('UNRESOLVED',(),0,('missing or over-bound observations',))
    violations=set();prior=None
    for i,(op,obs) in enumerate(zip(ops,observations)):
        if op.operation_id!=obs.operation_id or {s.product for s in obs.stock}!=set(contract.products):
            return PropertyResult('UNRESOLVED',tuple(sorted(violations)),i,('identity or product observation missing',))
        if len({r.reservation for r in obs.reservations})!=len(obs.reservations) or len({s.shipment for s in obs.shipments})!=len(obs.shipments):
            return PropertyResult('UNRESOLVED',tuple(sorted(violations)),i,('duplicate observation identity',))
        records={r.reservation:r for r in obs.reservations};previous={r.reservation:r for r in prior.reservations} if prior else {}
        shipments={s.shipment:s for s in obs.shipments};previous_shipments={s.shipment:s for s in prior.shipments} if prior else {}
        for stock in obs.stock:
            outstanding=sum(r.quantity-r.fulfilled for r in obs.reservations
                if r.product==stock.product and r.status in ('PENDING','CONFIRMED','PARTIAL'))
            if stock.on_hand!=stock.received-stock.shipped or stock.shipped!=sum(s.quantity for s in obs.shipments
                if records.get(s.reservation) and records[s.reservation].product==stock.product):
                violations.add('PHYSICAL_CONSERVATION')
            if stock.available!=stock.on_hand-outstanding:violations.add('AVAILABLE_RESERVATION_ACCOUNTING')
            if min(stock.on_hand,stock.available,stock.received,stock.shipped,outstanding)<0:
                violations.add('NONNEGATIVE_CAPACITY')
        for r in obs.reservations:
            if r.quantity<=0 or not (0<=r.fulfilled<=r.quantity):violations.add('NONNEGATIVE_CAPACITY')
            prior_r=previous.get(r.reservation)
            if prior_r and prior_r.status in ('COMPLETED','CANCELLED') and r!=prior_r:
                violations.add('TERMINAL_PRESERVATION')
        if any(shipments.get(k)!=v for k,v in previous_shipments.items()):violations.add('SHIPMENT_IDEMPOTENCE')
        if op.kind=='RETRY' and prior and (obs.stock!=prior.stock or obs.shipments!=prior.shipments):
            violations.add('SHIPMENT_IDEMPOTENCE')
        if op.kind in ('CONFIRM','FULFILL','COMPLETE','CANCEL','RELEASE','RETRY') and op.reservation in previous:
            if op.owner!=previous[op.reservation].owner and obs.accepted:violations.add('OWNER_ISOLATION')
        prior=obs
    return PropertyResult('VIOLATED' if violations else 'SATISFIED',tuple(sorted(violations)),len(ops))
