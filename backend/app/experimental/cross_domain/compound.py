"""Post-outcome exploratory compound inventory witness, outside the frozen pool."""
from hashlib import sha256
from .models import InventoryContract, InventoryOperation
from .planning import InventoryPlan


def partial_retry_cancel(contract: InventoryContract, quantity: int) -> InventoryPlan:
    if not (2<=quantity<=contract.max_quantity):raise ValueError('quantity outside compound bound')
    half=max(1,quantity//2)
    specs=(
      ('RECEIVE',dict(product='p1',quantity=quantity)),
      ('RESERVE',dict(product='p1',reservation='r1',owner='a1',quantity=quantity)),
      ('CONFIRM',dict(reservation='r1',owner='a1')),
      ('FULFILL',dict(reservation='r1',owner='a1',shipment='s1',quantity=half)),
      ('RETRY',dict(reservation='r1',owner='a1',shipment='s1')),
      ('CANCEL',dict(reservation='r1',owner='a1')),
      ('OBSERVE',{}),
    )
    ops=tuple(InventoryOperation(kind=kind,operation_id=f'compound-{i}',**args)
              for i,(kind,args) in enumerate(specs))
    identity=sha256('|'.join(x.canonical() for x in ops).encode()).hexdigest()[:16]
    return InventoryPlan('COMPOUND_PARTIAL_RETRY_CANCEL',identity,ops,
        'partial shipment followed by idempotent retry and remaining-reservation cancellation')
