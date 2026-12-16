"""Unsigned experimental plan execution and fresh-fixture replay."""
from dataclasses import dataclass
from time import perf_counter
from backend.app.contracts.models import TransitionContract, Observation
from backend.app.planner.synthesis import Plan
from backend.app.planner.analysis import compile_obligations
from backend.app.reference.model import ReferenceModel
from backend.app.verification.engine import compare
from .adapter import AdapterFailure, LocalRestAdapter


@dataclass(frozen=True)
class AdapterRun:
    status: str
    contract_hash: str
    adapter_hash: str
    target_build_sha256: str
    witness_id: str
    expected: tuple[Observation,...]
    actual: tuple[Observation,...]
    first_discrepancy_index: int | None
    affected_fields: tuple[str,...]
    failure_code: str | None
    operations_attempted: int
    reset_attempted: bool
    seconds: float
    final_state: tuple | None = None
    signed_release_authority: bool = False


def run_plan(contract: TransitionContract, plan: Plan, adapter: LocalRestAdapter) -> AdapterRun:
    start = perf_counter()
    expected, actual = [], []
    first, fields, failure = None, (), None
    final_state = None
    attempted = 0
    status = 'INCOMPATIBLE_PLAN'
    if plan.obligation_id not in {x.id for x in compile_obligations(contract)} or \
       len(plan.operations) > contract.max_actions:
        return AdapterRun(status,contract.authority_hash(),adapter.config.content_hash(),
            adapter.config.target_build_sha256,plan.trace_id,(),(),None,(),None,0,False,
            perf_counter()-start)
    try:
        adapter.reset()
        oracle = ReferenceModel(contract)
        for index, operation in enumerate(plan.operations):
            reference = oracle.apply(operation)
            attempted += 1
            candidate = adapter.apply(operation)
            expected.append(reference);actual.append(candidate)
            difference = compare(reference,candidate,plan,index,contract)
            if difference and first is None:
                first,fields = index,difference.affected_fields
        final = adapter.final_state()
        final_state = final
        last = expected[-1]
        final_expected = (last.active_policy,last.records,last.ledger)
        if final != final_expected and first is None:
            first,fields = len(plan.operations)-1,('quiescent_final_state',)
        status = 'DISCREPANCY' if first is not None else 'MATCH'
    except AdapterFailure as exc:
        failure = exc.code
        status = 'UNRESOLVED_' + exc.code
    except ValueError:
        failure = 'INVALID_SCENARIO'
        status = 'UNRESOLVED_INVALID_SCENARIO'
    return AdapterRun(status,contract.authority_hash(),adapter.config.content_hash(),
        adapter.config.target_build_sha256,plan.trace_id,tuple(expected),tuple(actual),
        first,fields,failure,attempted,True,perf_counter()-start,final_state)


@dataclass(frozen=True)
class AdapterReplay:
    status: str
    attempts: tuple[AdapterRun,...]


def replay(contract: TransitionContract, plan: Plan, adapter: LocalRestAdapter,
           original: AdapterRun, *, confirmations: int = 2) -> AdapterReplay:
    if confirmations < 1 or confirmations > 2:
        raise ValueError('replay bound must be one or two')
    if original.status != 'DISCREPANCY':return AdapterReplay('NOT_APPLICABLE',())
    attempts = tuple(run_plan(contract,plan,adapter) for _ in range(confirmations))
    if any(x.status.startswith('UNRESOLVED_') for x in attempts):
        return AdapterReplay('INCOMPLETE',attempts)
    if all(x.status == 'DISCREPANCY' and
           x.first_discrepancy_index == original.first_discrepancy_index and
           x.affected_fields == original.affected_fields and
           x.final_state == original.final_state and
           x.actual[x.first_discrepancy_index] == original.actual[original.first_discrepancy_index]
           for x in attempts):
        return AdapterReplay('CONFIRMED',attempts)
    if all(x.status == 'MATCH' for x in attempts):return AdapterReplay('NOT_REPRODUCED',attempts)
    return AdapterReplay('UNSTABLE',attempts)
