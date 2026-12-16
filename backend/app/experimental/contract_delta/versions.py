"""Narrow inventory version binding; reference and SQLite target guards are separate."""
from __future__ import annotations
from typing import Literal
from backend.app.experimental.cross_domain.models import InventoryContract,InventoryOperation
from backend.app.experimental.cross_domain.reference import InventoryReference
from backend.app.experimental.cross_domain.target import InventoryTarget
from backend.app.contracts.models import StrictModel

class InventoryVersion(StrictModel):
    version_id: str
    base_contract_hash: str
    fulfilment_rule: Literal['FULL_ONLY','PARTIAL_ALLOWED']

    def validate_base(self, contract: InventoryContract):
        if self.base_contract_hash!=contract.content_hash():raise ValueError('inventory base contract mismatch')

class VersionedInventoryReference:
    def __init__(self,contract:InventoryContract,version:InventoryVersion,fault=None):
        version.validate_base(contract);self.version=version;self.model=InventoryReference(contract,fault)
    def apply(self,op:InventoryOperation):
        if op.kind=='FULFILL' and self.version.fulfilment_rule=='FULL_ONLY':
            r=self.model.reservations.get(op.reservation)
            if r and op.quantity is not None and 0<op.quantity<r['quantity']-r['fulfilled']:
                return self.model._obs(op,False,'PARTIAL_NOT_ALLOWED')
        return self.model.apply(op)

class VersionedInventoryTarget:
    def __init__(self,contract:InventoryContract,version:InventoryVersion,fault=None,force_full_only=False):
        version.validate_base(contract);self.version=version;self.force_full_only=force_full_only
        self.target=InventoryTarget(contract,fault)
    def execute(self,op:InventoryOperation):
        if op.kind=='FULFILL' and (self.version.fulfilment_rule=='FULL_ONLY' or self.force_full_only):
            row=self.target.db.execute('SELECT quantity,fulfilled FROM reservations WHERE id=?',(op.reservation,)).fetchone()
            if row and op.quantity is not None and 0<op.quantity<row[0]-row[1]:
                return self.target._obs(op,False,'PARTIAL_NOT_ALLOWED')
        return self.target.execute(op)
    def close(self):self.target.close()
