"""Typed, bounded inventory observations and domain-bound obligation relationships."""
from __future__ import annotations
from hashlib import sha256
from typing import Literal
from pydantic import Field, model_validator
from backend.app.contracts.models import StrictModel

Kind = Literal['RECEIVE','RESERVE','CONFIRM','FULFILL','COMPLETE','CANCEL','RELEASE','RETRY','OBSERVE']
State = Literal['PENDING','CONFIRMED','PARTIAL','COMPLETED','CANCELLED']

class InventoryContract(StrictModel):
    schema_version: Literal[1] = 1
    contract_id: str = 'synthetic-inventory-v1'
    products: tuple[str,...] = ('p1','p2')
    owners: tuple[str,...] = ('a1','a2')
    max_operations: int = Field(default=12,ge=1,le=20)
    max_quantity: int = Field(default=100,ge=1,le=1000)
    approved_experimentally: Literal[True] = True

    @model_validator(mode='after')
    def validate_domain(self):
        if len(set(self.products))!=len(self.products) or len(set(self.owners))!=len(self.owners):
            raise ValueError('duplicate domain identity')
        if not self.products or not self.owners or any(not x for x in self.products+self.owners):
            raise ValueError('empty domain identity')
        return self

class InventoryOperation(StrictModel):
    kind: Kind
    operation_id: str = Field(min_length=1)
    product: str | None = None
    reservation: str | None = None
    owner: str | None = None
    quantity: int | None = None
    shipment: str | None = None

    @model_validator(mode='after')
    def required(self):
        required={
            'RECEIVE':('product','quantity'), 'RESERVE':('product','reservation','owner','quantity'),
            'CONFIRM':('reservation','owner'), 'FULFILL':('reservation','owner','shipment','quantity'),
            'COMPLETE':('reservation','owner'), 'CANCEL':('reservation','owner'),
            'RELEASE':('reservation','owner'), 'RETRY':('shipment','reservation','owner'),
            'OBSERVE':(),
        }[self.kind]
        if any(getattr(self,x) is None for x in required):raise ValueError('missing operation argument')
        if self.quantity is not None and self.kind in ('RECEIVE','RESERVE','FULFILL') and self.quantity<=0:
            raise ValueError('quantity must be positive')
        return self

class Reservation(StrictModel):
    reservation: str
    owner: str
    product: str
    quantity: int
    fulfilled: int
    status: State

class Stock(StrictModel):
    product: str
    on_hand: int
    available: int
    received: int
    shipped: int

class Shipment(StrictModel):
    shipment: str
    reservation: str
    quantity: int

class InventoryObservation(StrictModel):
    operation_id: str
    accepted: bool
    reason: str
    reservations: tuple[Reservation,...]
    stock: tuple[Stock,...]
    shipments: tuple[Shipment,...]

class SemanticObligation(StrictModel):
    schema_version: Literal[1] = 1
    domain: Literal['refund','inventory']
    obligation_id: str
    source_clause: str
    operation_types: tuple[str,...]
    entities: tuple[str,...]
    preconditions: tuple[str,...]
    postconditions: tuple[str,...]
    observations: tuple[str,...]
    dependencies: tuple[str,...]
    property_ids: tuple[str,...]
    witness_id: str | None
    related: tuple[str,...] = ()
    status: Literal['EXECUTABLE','UNSUPPORTED','UNRESOLVED']

class ObligationGraph(StrictModel):
    schema_version: Literal[1] = 1
    nodes: tuple[SemanticObligation,...]

    @model_validator(mode='after')
    def validate_edges(self):
        names={x.obligation_id for x in self.nodes}
        if len(names)!=len(self.nodes):raise ValueError('duplicate obligation identity')
        for x in self.nodes:
            if any(y not in names for y in x.related):raise ValueError('unknown related obligation')
            if x.status=='EXECUTABLE' and not x.witness_id:raise ValueError('executable obligation lacks witness')
        return self

    def identity(self):
        return sha256(self.canonical().encode()).hexdigest()
