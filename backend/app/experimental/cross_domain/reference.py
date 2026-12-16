"""Author-declared inventory state machine; independent of the SQLite target."""
from __future__ import annotations
from .models import InventoryContract, InventoryOperation, InventoryObservation, Reservation, Stock, Shipment

class InventoryReference:
    def __init__(self, contract: InventoryContract, fault: str | None=None):
        if fault not in (None,'RELEASE_ORIGINAL','CONFIRM_BYPASS','PERMIT_EXCESS_FULFILMENT','REMOVE_PRODUCT_ISOLATION','REMOVE_OWNER_ISOLATION','PERMIT_DUPLICATE_SHIPMENT','REOPEN_COMPLETED'):
            raise ValueError('unsupported reference alternative')
        self.contract=contract;self.fault=fault
        self.stock={p:dict(on_hand=0,available=0,received=0,shipped=0) for p in contract.products}
        self.reservations={};self.shipments={}

    def apply(self, op: InventoryOperation) -> InventoryObservation:
        if op.product is not None and op.product not in self.contract.products:return self._obs(op,False,'UNKNOWN_PRODUCT')
        if op.owner is not None and op.owner not in self.contract.owners:return self._obs(op,False,'UNKNOWN_OWNER')
        if op.quantity is not None and op.quantity>self.contract.max_quantity:return self._obs(op,False,'QUANTITY_BOUND')
        r=self.reservations.get(op.reservation)
        if op.kind=='RECEIVE':
            s=self.stock[op.product];s['on_hand']+=op.quantity;s['available']+=op.quantity;s['received']+=op.quantity
            return self._obs(op,True,'RECEIVED')
        if op.kind=='RESERVE':
            if r:return self._obs(op,False,'DUPLICATE_RESERVATION')
            s=self.stock[op.product]
            available=sum(z['available'] for z in self.stock.values()) if self.fault=='REMOVE_PRODUCT_ISOLATION' else s['available']
            if available<op.quantity:return self._obs(op,False,'INSUFFICIENT_AVAILABLE')
            s['available']-=op.quantity
            self.reservations[op.reservation]=dict(owner=op.owner,product=op.product,quantity=op.quantity,fulfilled=0,status='PENDING')
            return self._obs(op,True,'RESERVED')
        if op.kind=='OBSERVE':return self._obs(op,True,'OBSERVED')
        if op.kind=='RETRY':
            sh=self.shipments.get(op.shipment)
            if not sh or sh[0]!=op.reservation:return self._obs(op,False,'UNKNOWN_SHIPMENT')
            if not r or (op.owner!=r['owner'] and self.fault!='REMOVE_OWNER_ISOLATION'):
                return self._obs(op,False,'NOT_OWNER')
            if self.fault=='PERMIT_DUPLICATE_SHIPMENT':
                s=self.stock[r['product']];s['on_hand']-=sh[1];s['shipped']+=sh[1]
                return self._obs(op,True,'SHIPPED_AGAIN')
            return self._obs(op,True,'ALREADY_APPLIED')
        if not r:return self._obs(op,False,'UNKNOWN_RESERVATION')
        if op.owner!=r['owner'] and self.fault!='REMOVE_OWNER_ISOLATION':return self._obs(op,False,'NOT_OWNER')
        state=r['status'];remaining=r['quantity']-r['fulfilled']
        if op.kind=='CONFIRM':
            if state!='PENDING':return self._obs(op,False,'INVALID_STATE')
            r['status']='CONFIRMED';return self._obs(op,True,'CONFIRMED')
        if op.kind=='FULFILL':
            if state not in (('PENDING','CONFIRMED','PARTIAL') if self.fault=='CONFIRM_BYPASS' else ('CONFIRMED','PARTIAL')):
                return self._obs(op,False,'INVALID_STATE')
            if op.shipment in self.shipments:return self._obs(op,False,'DUPLICATE_SHIPMENT')
            if op.quantity>remaining and self.fault!='PERMIT_EXCESS_FULFILMENT':return self._obs(op,False,'EXCEEDS_RESERVATION')
            s=self.stock[r['product']]
            if s['on_hand']<op.quantity:return self._obs(op,False,'INSUFFICIENT_ON_HAND')
            s['on_hand']-=op.quantity;s['shipped']+=op.quantity;r['fulfilled']+=op.quantity;r['status']='PARTIAL'
            self.shipments[op.shipment]=(op.reservation,op.quantity)
            return self._obs(op,True,'FULFILLED')
        if op.kind=='COMPLETE':
            if state not in (('PARTIAL','COMPLETED') if self.fault=='REOPEN_COMPLETED' else ('PARTIAL',)) or remaining!=0:
                return self._obs(op,False,'INVALID_STATE')
            r['status']='COMPLETED';return self._obs(op,True,'COMPLETED')
        if op.kind in ('CANCEL','RELEASE'):
            allowed=('PARTIAL',) if op.kind=='RELEASE' else ('PENDING','CONFIRMED','PARTIAL')
            if state not in allowed or (op.kind=='RELEASE' and remaining==0):return self._obs(op,False,'INVALID_STATE')
            self.stock[r['product']]['available']+=r['quantity'] if self.fault=='RELEASE_ORIGINAL' else remaining
            r['status']='CANCELLED';return self._obs(op,True,'RELEASED' if op.kind=='RELEASE' else 'CANCELLED')
        raise ValueError('unsupported operation')

    def _obs(self,op,accepted,reason):
        return InventoryObservation(operation_id=op.operation_id,accepted=accepted,reason=reason,
            reservations=tuple(Reservation(reservation=k,**v) for k,v in sorted(self.reservations.items())),
            stock=tuple(Stock(product=k,**v) for k,v in sorted(self.stock.items())),
            shipments=tuple(Shipment(shipment=k,reservation=v[0],quantity=v[1]) for k,v in sorted(self.shipments.items())))
