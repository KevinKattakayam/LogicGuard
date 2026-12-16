"""Interaction evidence evaluated against the approved reference contract."""
from dataclasses import dataclass
from typing import Callable
from backend.app.contracts.models import TransitionContract
from backend.app.planner.interactions import synthesize_interactions, InteractionObligation
from backend.app.verification.engine import execute, RunResult
from backend.app.assurance.replay import confirm, ReplayReport
from backend.app.assurance.minimize import minimize, ReductionReport
from backend.app.assurance.diagnosis import diagnose, Diagnosis
from backend.app.reference.model import ReferenceModel


def compound_evidence_valid(contract: TransitionContract, obligation: InteractionObligation,
                            result: RunResult) -> bool:
    """Recompute the compound predicate from complete reference and candidate effects."""
    plan = obligation.plan
    if plan is None or result.status != 'COMPLETE':
        return False
    operations = plan.operations
    cut = plan.activation_index
    if not (0 < cut < len(operations)-1 and operations[cut].kind == 'ACTIVATE'
            and operations[-1].kind == 'DISBURSE'
            and len(result.expected) == len(operations) == len(result.actual)
            and result.operations_executed == len(operations)):
        return False
    try:
        oracle = ReferenceModel(contract)
        recomputed = tuple(oracle.apply(op) for op in operations)
    except (ValueError, RuntimeError):
        return False
    if recomputed != result.expected or not result.expected[cut].accepted or \
            result.expected[cut].reason != 'ACTIVATED':
        return False
    # The target operation must act on a state actually established by the
    # candidate. A prior divergence cannot establish this isolated coverage.
    if result.actual[:-1] != result.expected[:-1]:
        return False
    before = result.expected[cut-1]
    pre_final = result.expected[-2]
    final = result.expected[-1]
    target = operations[-1]
    record = next((r for r in pre_final.records if r.refund_id == target.refund_id), None)
    if record is None or record.status != 'APPROVED' or record.account_id != target.account_id:
        return False
    if obligation.id.endswith(':approval_cap'):
        historical = sum(amount for _, account, amount in before.ledger if account == target.account_id)
        return (historical > 0 and record.approval_policy == contract.old_policy.version
                and historical + sum(r.amount_minor for r in pre_final.records
                    if r.account_id == target.account_id and r.status == 'APPROVED')
                    > contract.new_policy.aggregate_cap_minor
                and final.reason == 'AGGREGATE_CAP' and not final.accepted)
    if obligation.id.endswith(':account_cap'):
        filled = sum(amount for _, account, amount in pre_final.ledger if account == 'a1')
        return (target.account_id == 'a2' and filled == contract.new_policy.aggregate_cap_minor
                and record.approval_policy == contract.old_policy.version
                and final.reason == 'PAID' and final.accepted)
    if obligation.id.endswith(':recheck_policy'):
        return (record.approval_policy == contract.old_policy.version
                and record.amount_minor > contract.new_policy.approval_limit_minor
                and final.reason == 'PAYMENT_RECHECK' and not final.accepted)
    return False


@dataclass(frozen=True)
class InteractionEvidence:
    obligation: InteractionObligation
    status: str
    reason: str
    result: RunResult | None = None
    replay: ReplayReport | None = None
    reduction: ReductionReport | None = None
    diagnosis: Diagnosis | None = None


@dataclass(frozen=True)
class InteractionReport:
    scope: str
    decision: str
    entries: tuple[InteractionEvidence, ...]
    executed_traces: int
    business_operations: int
    reference_executions: int
    replay_executions: int
    unresolved: tuple[str, ...]
    blocking: tuple[str, ...]


def evaluate_interactions(contract: TransitionContract, candidate: str = 'correct', *,
                          trace_budget: int = 24, operation_budget: int = 160,
                          should_stop: Callable[[], bool] | None = None) -> InteractionReport:
    if trace_budget < 0 or operation_budget < 0:
        raise ValueError('negative interaction budget')
    obligations=synthesize_interactions(contract)
    entries=[];traces=operations=replays=0;unresolved=[];blocking=[]
    for obligation in obligations:
        if should_stop and should_stop():
            from backend.app.verification.engine import RunAborted
            raise RunAborted("synthetic run cancelled or deadline exceeded")
        plan=obligation.plan
        if obligation.status=='INAPPLICABLE':
            entries.append(InteractionEvidence(obligation,'INAPPLICABLE',obligation.reason))
            continue
        if plan is None or traces>=trace_budget or operations+len(plan.operations)>operation_budget:
            why=obligation.reason if plan is None else 'execution budget exhausted'
            entries.append(InteractionEvidence(obligation,'UNRESOLVED',why))
            unresolved.append(obligation.id)
            continue
        fault=None if candidate=='correct' else candidate
        result=(execute(contract,plan,fault,should_stop=should_stop)
                if should_stop is not None else execute(contract,plan,fault))
        traces+=1;operations+=result.operations_executed
        if result.status!='COMPLETE':
            entries.append(InteractionEvidence(obligation,'UNRESOLVED',result.status,result))
            unresolved.append(obligation.id)
            continue
        if not compound_evidence_valid(contract, obligation, result):
            entries.append(InteractionEvidence(obligation,'UNRESOLVED','compound predicate or final operation absent',result))
            unresolved.append(obligation.id)
            continue
        # A discrepancy before the target probe can change the state feeding the
        # interaction; preserve it, but do not claim this interaction was isolated.
        if any(d.operation_index<len(plan.operations)-1 for d in result.discrepancies):
            entries.append(InteractionEvidence(obligation,'UNRESOLVED','earlier discrepancy changed compound preconditions',result))
            unresolved.append(obligation.id)
            continue
        if result.discrepancies:
            replay=confirm(contract,plan,candidate,result,confirmations=2,execution_budget=2,
                           should_stop=should_stop)
            replays+=len(replay.attempts)
            if replay.status=='CONFIRMED':
                reduction=minimize(contract,plan,candidate,replay,attempt_budget=40,
                                    should_stop=should_stop)
                diagnosis=diagnose(contract,plan,replay,candidate,execution_budget=3,
                                    should_stop=should_stop)
                entries.append(InteractionEvidence(obligation,'VIOLATED','final probe discrepancy replay confirmed',
                                                   result,replay,reduction,diagnosis))
                blocking.append(replay.target_fingerprint)
            else:
                entries.append(InteractionEvidence(obligation,'UNRESOLVED',replay.status,result,replay))
                unresolved.append(obligation.id)
        else:
            entries.append(InteractionEvidence(obligation,'SATISFIED','complete matching compound-state observations',result))
    return InteractionReport('experimental interaction-directed bounded scope',
        'BLOCK' if blocking else 'HOLD' if unresolved else 'PASS',tuple(entries),traces,operations,
        sum(x.reference_executions for x in obligations)+operations,replays,tuple(unresolved),tuple(sorted(set(blocking))))
