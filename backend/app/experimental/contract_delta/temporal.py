"""Separately versioned history property: confirmed authorization before fulfilment."""
from __future__ import annotations
from dataclasses import dataclass
from backend.app.experimental.cross_domain.models import InventoryContract,InventoryOperation,InventoryObservation
from backend.app.experimental.cross_domain.properties import check_inventory

@dataclass(frozen=True)
class InventoryPropertyV2:
    version: int
    status: str
    violations: tuple[str,...]
    unresolved: tuple[str,...]
    checked_operations: int
    source_clause: str='inventory-v1:CONFIRM_BEFORE_FULFIL'


def check_inventory_v2(contract: InventoryContract, operations: tuple[InventoryOperation,...],
                       observations: tuple[InventoryObservation,...]) -> InventoryPropertyV2:
    base=check_inventory(contract,operations,observations)
    if base.status=='UNRESOLVED':
        return InventoryPropertyV2(2,'UNRESOLVED',base.violations,base.unresolved,base.checked)
    violations=set(base.violations)
    confirmed:dict[str,str]={}
    for op,obs in zip(operations,observations):
        if op.kind=='CONFIRM' and obs.accepted:
            confirmed[op.reservation]=op.owner
        if op.kind in ('CANCEL','RELEASE','COMPLETE') and obs.accepted:
            confirmed.pop(op.reservation,None)
        if op.kind=='FULFILL' and obs.accepted and confirmed.get(op.reservation)!=op.owner:
            violations.add('TEMPORAL_CONFIRM_BEFORE_FULFIL')
        # RETRY of an existing shipment is checked for physical idempotence by
        # property v1; it does not require a new confirmation event.
    return InventoryPropertyV2(2,'VIOLATED' if violations else 'SATISFIED',tuple(sorted(violations)),(),len(operations))
