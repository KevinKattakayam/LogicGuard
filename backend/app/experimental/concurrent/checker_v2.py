"""Bounded exhaustive checker for explicit operation-local observation semantics."""
from backend.app.contracts.models import TransitionContract
from backend.app.contracts.validation import require_authority
from backend.app.reference.model import ReferenceModel
from .models import CheckResult
from .v2 import OperationHistoryV2, LocalResponse


def _result(status, reason, **details):
    return CheckResult(status=status, reason=reason, **details)


def validate_structure(contract: TransitionContract, h: OperationHistoryV2, max_states: int):
    if max_states < 1 or len(h.operations) > 4 or not h.operations:
        return _result('MALFORMED_HISTORY', 'invalid search bound or operation count')
    if h.contract_hash != contract.authority_hash() or h.fixture_id != contract.fixture_id:
        return _result('UNSUPPORTED_SEMANTICS', 'contract or fixture identity mismatch')
    if len(h.setup)+len(h.operations)+1 > contract.max_actions:
        return _result('MALFORMED_HISTORY', 'history exceeds approved action bound')
    try:
        require_authority(contract)
    except ValueError:
        return _result('UNSUPPORTED_SEMANTICS', 'contract lacks approved authority')
    if h.final_state is None:
        return _result('MISSING_REQUIRED_OBSERVATION', 'quiescent final state missing')
    if h.final_operation.kind != 'OBSERVE' or h.final_state.observation.operation_id != h.final_operation.operation_id:
        return _result('MALFORMED_HISTORY', 'final observation identity mismatch')
    if len(h.setup) != len(h.setup_observations):
        return _result('MISSING_REQUIRED_OBSERVATION', 'setup observation missing')
    if h.final_state.used_operation_ids is not None and len(h.final_state.used_operation_ids) != len(set(h.final_state.used_operation_ids)):
        return _result('MALFORMED_HISTORY', 'duplicate observed idempotency identity')
    ids = [x.operation_id for x in h.setup] + [x.operation.operation_id for x in h.operations] + [h.final_operation.operation_id]
    if len(ids) != len(set(ids)):
        return _result('MALFORMED_HISTORY', 'duplicate operation identity')
    clients = {x.client_id:x.mode for x in h.clients}
    if len(clients) != len(h.clients):
        return _result('MALFORMED_HISTORY', 'duplicate client declaration')
    events = []
    for x in h.operations:
        if x.client.client_id not in clients or x.invocation.client_id != x.client.client_id or x.invocation.operation_id != x.operation.operation_id:
            return _result('MALFORMED_HISTORY', 'client or invocation identity mismatch')
        events.append(x.invocation.event_index)
        if x.completion is None or x.completion.status == 'TIMED_OUT':
            return _result('INCOMPLETE_HISTORY', 'missing or timed-out operation may have effects')
        if x.completion.status == 'FAILED':
            return _result('INFRASTRUCTURE_ERROR', 'operation failed without business result')
        if x.completion.operation_id != x.operation.operation_id or x.completion.event_index <= x.invocation.event_index:
            return _result('MALFORMED_HISTORY', 'completion identity or ordering mismatch')
        events.append(x.completion.event_index)
        if x.completion.local is None:
            return _result('MISSING_REQUIRED_OBSERVATION', 'operation-local response missing')
        if x.completion.local.operation_id != x.operation.operation_id:
            return _result('MALFORMED_HISTORY', 'local response identity mismatch')
        for snap in (x.completion.atomic_snapshot,):
            if snap and snap.observation.operation_id != x.operation.operation_id:
                return _result('MALFORMED_HISTORY', 'atomic snapshot identity mismatch')
    events += [x.event_index for x in h.synchronization]
    if len(events) != len(set(events)) or h.final_state.captured_after_event <= max(events):
        return _result('MALFORMED_HISTORY', 'duplicate event or nonquiescent final observation')
    for a in h.operations:
        for b in h.operations:
            if a is not b and a.client.client_id == b.client.client_id and clients[a.client.client_id] == 'SEQUENTIAL':
                if a.invocation.event_index < b.invocation.event_index < a.completion.event_index:
                    return _result('MALFORMED_HISTORY', 'sequential client has overlapping requests')
    opids = {x.operation.operation_id for x in h.operations}
    for d in h.dependencies:
        if d.before not in opids or d.after not in opids or d.before == d.after or not d.reason:
            return _result('MALFORMED_HISTORY', 'invalid explicit dependency')
    return None


def precedence(h: OperationHistoryV2):
    edges = {(a.operation.operation_id,b.operation.operation_id,'REAL_TIME') for a in h.operations for b in h.operations
             if a is not b and a.completion.event_index < b.invocation.event_index}
    edges.update((d.before,d.after,'EXPLICIT:'+d.reason) for d in h.dependencies)
    return tuple(sorted(edges))


def _matches(expected, actual: LocalResponse, atomic):
    return (LocalResponse.from_observation(expected) == actual and
            (atomic is None or atomic.observation == expected))


def _final_matches(model, h):
    expected = model.apply(h.final_operation)
    actual = h.final_state
    return expected == actual.observation and (actual.used_operation_ids is None or
        set(actual.used_operation_ids) == model.operations)


def check_v2(contract: TransitionContract, h: OperationHistoryV2, *, max_states: int = 1000):
    invalid = validate_structure(contract,h,max_states)
    if invalid: return invalid
    edges = precedence(h)
    ids = {x.operation.operation_id for x in h.operations}
    incoming = {x:{a for a,b,_ in edges if b==x} for x in ids}
    if not any(not required for required in incoming.values()):
        return _result('MALFORMED_HISTORY','cyclic precedence',precedence=edges)
    # General cycle detection, including cycles outside the initial frontier.
    remaining=set(ids);done=set()
    while remaining:
        ready={x for x in remaining if incoming[x]<=done}
        if not ready:return _result('MALFORMED_HISTORY','cyclic precedence',precedence=edges)
        done.update(ready);remaining-=ready
    try:
        base=ReferenceModel(contract)
        for op,observed in zip(h.setup,h.setup_observations):
            if base.apply(op)!=observed:
                return _result('INFRASTRUCTURE_ERROR','setup differs from approved reference')
    except Exception as exc:
        return _result('INFRASTRUCTURE_ERROR',f'invalid setup: {type(exc).__name__}')
    byid={x.operation.operation_id:x for x in h.operations}
    explored=0;orders=0;found=None;exhausted=False
    def visit(prefix):
        nonlocal explored,orders,found,exhausted
        if found is not None or exhausted:return
        if explored>=max_states:exhausted=True;return
        explored+=1
        model=ReferenceModel(contract)
        try:
            for op in h.setup:model.apply(op)
            for ident in prefix:
                item=byid[ident];expected=model.apply(item.operation)
                if not _matches(expected,item.completion.local,item.completion.atomic_snapshot):return
            if len(prefix)==len(byid):
                orders+=1
                if _final_matches(model,h):found=prefix
                return
        except Exception:return
        for ident in sorted(ids-set(prefix)):
            if incoming[ident]<=set(prefix):visit(prefix+(ident,))
    visit(())
    details={'states_explored':explored,'complete_orders_considered':orders,'precedence':edges,
             'auxiliary_excluded':tuple(x.operation.operation_id for x in h.operations if x.completion.auxiliary_snapshot)}
    if found is not None:return _result('VALID_EXPLANATION_FOUND','one permitted order explains local responses and final state',explanation=found,**details)
    if exhausted:return _result('UNRESOLVED_BUDGET','search-state budget exhausted',**details)
    return _result('NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH','complete bounded search found no explanation',**details)
