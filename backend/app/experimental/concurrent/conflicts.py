"""Conservative semantic read/write dependencies, not schedule pruning proof."""
from dataclasses import dataclass
from backend.app.contracts.models import TransitionContract, TypedOperation
from backend.app.contracts.validation import require_authority
from backend.app.reference.model import ReferenceModel


@dataclass(frozen=True)
class StateAccess:
    mode: str
    scope: str
    identity: str
    rule: str
    reason: str


@dataclass(frozen=True)
class SemanticConflict:
    left_operation: str
    right_operation: str
    state_scope: str
    state_identity: str
    left_access: StateAccess
    right_access: StateAccess
    relationship: str
    reason: str


@dataclass(frozen=True)
class ConflictAssessment:
    status: str
    potential: tuple[SemanticConflict, ...]
    reason: str


def accesses(contract: TransitionContract, op: TypedOperation) -> tuple[StateAccess, ...]:
    require_authority(contract)
    out=[StateAccess('WRITE','operation_id',op.operation_id,'idempotency',
                     'operation identities are recorded atomically')]
    if op.kind=='ACTIVATE':
        out.append(StateAccess('WRITE','policy','active','activation',
                               'activation changes the globally visible policy'))
        return tuple(out)
    out.append(StateAccess('READ','policy','active','policy_visibility',
                           'operation observes or records active policy provenance'))
    if op.kind=='OBSERVE':
        out.append(StateAccess('READ','ledger','*','aggregate',
                               'quiescent observation reads all account effects'))
        return tuple(out)
    out.append(StateAccess('READ','refund',op.refund_id,'account_ownership',
                           'refund ownership and lifecycle select the record'))
    if op.kind=='CREATE':
        out.append(StateAccess('WRITE','refund',op.refund_id,'creation',
                               'creation claims a globally unique refund identifier'))
    if op.kind in ('APPROVE','REJECT','DISBURSE','RETRY'):
        out.append(StateAccess('WRITE','refund',op.refund_id,'lifecycle',
                               'operation may change lifecycle or provenance'))
    if op.kind=='APPROVE':
        out.append(StateAccess('READ','authorization',op.actor_role or '', 'pending',
                               'approved role and individual threshold authorize approval'))
        if contract.rule('pending')=='CREATION_POLICY':
            out.append(StateAccess('READ','refund',op.refund_id,'creation_policy',
                                   'creation policy determines approval eligibility'))
    if op.kind in ('DISBURSE','RETRY'):
        out.extend((StateAccess('READ','ledger',op.account_id,'aggregate',
                                'account payout sum determines remaining capacity'),
                    StateAccess('WRITE','ledger',op.account_id,'ACTIVE_CAP',
                                'successful payment changes account settlement'),
                    StateAccess('READ','refund',op.refund_id,'NO_DUPLICATE_PAYOUT',
                                'payment checks whether refund was settled')))
    return tuple(out)


def conflicts(contract: TransitionContract, left: TypedOperation,
              right: TypedOperation) -> tuple[SemanticConflict, ...]:
    out=[]
    for a in accesses(contract,left):
        for b in accesses(contract,right):
            if a.scope==b.scope and a.identity==b.identity and 'WRITE' in (a.mode,b.mode):
                out.append(SemanticConflict(left.operation_id,right.operation_id,a.scope,a.identity,a,b,
                    'POTENTIAL',f'{a.reason}; {b.reason}'))
    return tuple(out)


def assess_conflict(contract, scenario, history=None, checker_result=None):
    """Progression of evidence; a registry label alone never establishes coverage."""
    potential=conflicts(contract,*scenario.probes) if len(scenario.probes)==2 else ()
    if len(scenario.probes)!=2 or not scenario.setup:
        return ConflictAssessment('UNRESOLVED',potential,'no executable two-operation fixture')
    oracle=ReferenceModel(contract)
    try:reachable=all(oracle.apply(x).accepted for x in scenario.setup)
    except ValueError:reachable=False
    if not reachable:return ConflictAssessment('UNRESOLVED',potential,'setup not reference-reachable')
    if not potential and 'independent_accounts' not in scenario.obligation_id:
        return ConflictAssessment('UNRESOLVED',potential,'no supported shared-state dependency')
    if history is None:
        return ConflictAssessment('FEASIBLE',potential,'reference-reachable setup; execution pending')
    ops=history.operations
    if {x.operation.operation_id for x in ops}!={x.operation_id for x in scenario.probes} or any(
            x.completion is None or x.completion.status!='RETURNED' for x in ops):
        return ConflictAssessment('UNRESOLVED',potential,'required operations did not complete')
    if max(x.invocation.event_index for x in ops)>=min(x.completion.event_index for x in ops):
        return ConflictAssessment('UNRESOLVED',potential,'required overlap not observed')
    if checker_result and checker_result.status=='NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH':
        return ConflictAssessment('OBSERVED_VIOLATION',potential,'complete checker search excluded every legal order')
    return ConflictAssessment('EXECUTED',potential,'overlap observed; no confirmed violation')
