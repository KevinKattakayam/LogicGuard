"""Post-V2-A property-set v2; original frozen V2-A property code is unchanged."""
from __future__ import annotations
from dataclasses import dataclass
from backend.app.contracts.models import TransitionContract, TypedOperation, Observation, Status
from backend.app.experimental.oracle_assurance.properties import check_properties

@dataclass(frozen=True)
class RefundPropertyV2:
    version: int
    status: str
    violations: tuple[str,...]
    source_clause: str


def check_refund_v2(contract: TransitionContract, operations: tuple[TypedOperation,...],
                    observations: tuple[Observation,...]) -> RefundPropertyV2:
    original=check_properties(contract,operations,observations)
    if original.status=='UNRESOLVED':
        return RefundPropertyV2(2,'UNRESOLVED',original.violations,'REJECTED_TERMINAL')
    violations=set(original.violations)
    for i in range(1,len(operations)):
        op=operations[i];before={r.refund_id:r for r in observations[i-1].records}
        after={r.refund_id:r for r in observations[i].records}
        prior=before.get(op.refund_id)
        if prior and prior.status==Status.REJECTED and op.kind in ('APPROVE','REJECT','DISBURSE','RETRY'):
            if observations[i].accepted or after.get(op.refund_id)!=prior:
                violations.add('REJECTED_TERMINAL')
    return RefundPropertyV2(2,'VIOLATED' if violations else 'SATISFIED',tuple(sorted(violations)),'REJECTED_TERMINAL')
