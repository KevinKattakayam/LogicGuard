"""Small exhaustive linearizability checker against the approved sequential oracle."""
from backend.app.contracts.models import TransitionContract
from backend.app.contracts.validation import require_authority
from backend.app.reference.model import ReferenceModel
from .models import OperationHistory, CheckResult
from .v2 import OperationHistoryV2
from .checker_v2 import check_v2
from pydantic import ValidationError
import json


def check_history_data(contract: TransitionContract, payload: dict, *, max_states: int = 1000) -> CheckResult:
    """Parse untrusted experimental history data without calling malformed input a defect."""
    if not isinstance(payload, dict) or payload.get('schema_version') not in (1, 2):
        return CheckResult(status='UNSUPPORTED_SEMANTICS', reason='unsupported history schema')
    try:
        history = (OperationHistoryV2 if payload['schema_version'] == 2 else OperationHistory).model_validate_json(json.dumps(payload))
    except (ValidationError, TypeError, ValueError):
        return CheckResult(status='MALFORMED_HISTORY', reason='typed history validation failed')
    return check_history(contract, history, max_states=max_states)


def check_history(contract: TransitionContract, history: OperationHistory, *, max_states: int = 1000) -> CheckResult:
    if isinstance(history, OperationHistoryV2):
        return check_v2(contract, history, max_states=max_states)
    if max_states < 1:
        raise ValueError('max_states must be positive')
    try:
        require_authority(contract)
    except ValueError:
        return CheckResult(status='UNSUPPORTED_SEMANTICS', reason='approved contract authority unavailable')
    if history.contract_hash != contract.authority_hash() or history.fixture_id != contract.fixture_id:
        return CheckResult(status='UNSUPPORTED_SEMANTICS', reason='contract or fixture identity mismatch')
    if history.visibility.model != 'ATOMIC_LINEARIZABLE':
        return CheckResult(status='UNSUPPORTED_SEMANTICS', reason='unsupported policy visibility model')
    if not history.operations or any(x.completion is None or x.completion.status == 'TIMED_OUT'
                                      for x in history.operations) or history.final_observation is None:
        return CheckResult(status='INCOMPLETE_HISTORY', reason='missing or timed-out operation may have modified state')
    if any(x.completion.status == 'FAILED' for x in history.operations):
        return CheckResult(status='INFRASTRUCTURE_ERROR', reason='candidate operation failed without business observation')
    activations = tuple(x for x in history.setup if x.kind == 'ACTIVATE') + tuple(
        x.operation for x in history.operations if x.operation.kind == 'ACTIVATE')
    if activations:
        if len(activations) != 1 or history.activation is None or any(
            x.operation_id != history.activation.operation_id or
            history.activation.from_version != contract.old_policy.version or
            history.activation.to_version != contract.new_policy.version or
            history.activation.activation_id != contract.change.activation_id for x in activations):
            return CheckResult(status='UNSUPPORTED_SEMANTICS', reason='activation event identity missing or mismatched')
    try:
        baseline = ReferenceModel(contract)
        for op, actual in zip(history.setup, history.setup_observations):
            if baseline.apply(op) != actual:
                return CheckResult(status='INFRASTRUCTURE_ERROR', reason='candidate setup differs from approved reference')
    except Exception as exc:
        return CheckResult(status='INFRASTRUCTURE_ERROR', reason=f'invalid setup: {type(exc).__name__}')
    ops = history.operations
    predecessor = {i: {j for j, other in enumerate(ops) if j != i and
        other.completion.event_index < item.invocation.event_index}
        for i, item in enumerate(ops)}
    explored = 0
    leaves = 0
    found: tuple[str, ...] | None = None
    exhausted = False

    def visit(prefix: tuple[int, ...]):
        nonlocal explored, leaves, found, exhausted
        if found is not None or exhausted:
            return
        if explored >= max_states:
            exhausted = True
            return
        explored += 1
        model = ReferenceModel(contract)
        try:
            for setup in history.setup:
                model.apply(setup)
            for index in prefix:
                if model.apply(ops[index].operation) != ops[index].completion.observation:
                    return
            if len(prefix) == len(ops):
                leaves += 1
                if model.apply(history.final_operation) == history.final_observation:
                    found = tuple(ops[i].operation.operation_id for i in prefix)
                return
        except Exception:
            return
        included = set(prefix)
        for i in range(len(ops)):
            if i not in included and predecessor[i] <= included:
                visit(prefix + (i,))

    visit(())
    if found is not None:
        return CheckResult(status='VALID_EXPLANATION_FOUND', explanation=found,
                           states_explored=explored, complete_orders_considered=leaves,
                           reason='observed operations and final effects match one permitted order')
    if exhausted:
        return CheckResult(status='UNRESOLVED_BUDGET', states_explored=explored,
                           complete_orders_considered=leaves, reason='declared state-search budget exhausted')
    return CheckResult(status='NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH',
                       states_explored=explored, complete_orders_considered=leaves,
                       reason='no real-time-consistent order explains responses and final effects')
