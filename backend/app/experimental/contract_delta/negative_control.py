"""Post-outcome common-mode terminal-response negative control, outside frozen pool."""
from __future__ import annotations
from hashlib import sha256
from pathlib import Path
from backend.app.experimental.cross_domain.models import InventoryContract
from backend.app.experimental.cross_domain.planning import inventory_plans
from .versions import InventoryVersion,VersionedInventoryReference,VersionedInventoryTarget
from .temporal import check_inventory_v2

class ReopenCompletedTarget:
    """Controlled response mutation over the independent SQLite target."""
    def __init__(self,contract,version):self.wrapped=VersionedInventoryTarget(contract,version)
    def execute(self,op):
        if op.kind=='COMPLETE':
            row=self.wrapped.target.db.execute('SELECT status FROM reservations WHERE id=?',(op.reservation,)).fetchone()
            if row and row[0]=='COMPLETED':
                return self.wrapped.target._obs(op,True,'COMPLETED')
        return self.wrapped.execute(op)
    def close(self):self.wrapped.close()


def run_terminal_negative(quantity:int=8):
    contract=InventoryContract();old=InventoryVersion(version_id='terminal-old',base_contract_hash=contract.content_hash(),fulfilment_rule='FULL_ONLY')
    new=InventoryVersion(version_id='terminal-new',base_contract_hash=contract.content_hash(),fulfilment_rule='PARTIAL_ALLOWED')
    plan=next(p for p in inventory_plans(contract,quantity,max(2,quantity//2)) if p.obligation_id=='TERMINAL_PRESERVATION')
    old_ref=VersionedInventoryReference(contract,old);old_target=VersionedInventoryTarget(contract,old)
    new_ref=VersionedInventoryReference(contract,new,'REOPEN_COMPLETED');new_target=ReopenCompletedTarget(contract,new)
    try:
        worlds={
          'previous_reference':tuple(old_ref.apply(x) for x in plan.operations),
          'previous_target':tuple(old_target.execute(x) for x in plan.operations),
          'updated_reference':tuple(new_ref.apply(x) for x in plan.operations),
          'updated_target':tuple(new_target.execute(x) for x in plan.operations),
        }
    finally:old_target.close();new_target.close()
    old_last=worlds['previous_reference'][-1];new_last=worlds['updated_target'][-1]
    properties={k:check_inventory_v2(contract,plan.operations,v) for k,v in worlds.items()}
    return {'scope':'UNSIGNED_V2C_EXPLORATORY','contract_hash':contract.content_hash(),
        'old_version':old.content_hash(),'new_version':new.content_hash(),'witness_id':plan.trace_id,
        'operations':[x.model_dump(mode='json') for x in plan.operations],
        'worlds':{k:[x.model_dump(mode='json') for x in v] for k,v in worlds.items()},
        'properties':{k:{'status':v.status,'violations':v.violations} for k,v in properties.items()},
        'old_final_accepted':old_last.accepted,'new_final_accepted':new_last.accepted,
        'new_reference_target_agree':worlds['updated_reference']==worlds['updated_target'],
        'source_hash':sha256(Path(__file__).read_bytes()).hexdigest(),
        'limitation':'authored output-level shared fault; property v2 cannot prove terminal response semantics'}
