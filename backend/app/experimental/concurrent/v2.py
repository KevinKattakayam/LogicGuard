"""Experimental operation-local history schema; no V1 release authority."""
from typing import Literal
from pydantic import Field
from backend.app.contracts.models import StrictModel, TypedOperation, Observation, PolicyProvenance
from .models import LogicalClient, OperationInvocation, SynchronizationEvent


class LocalResponse(StrictModel):
    operation_id: str
    accepted: bool
    reason: str
    active_policy: str
    provenance: PolicyProvenance | None = None

    @classmethod
    def from_observation(cls, observation: Observation):
        return cls(operation_id=observation.operation_id, accepted=observation.accepted,
                   reason=observation.reason, active_policy=observation.active_policy,
                   provenance=observation.provenance)


class AtomicSnapshot(StrictModel):
    observation: Observation
    capture: Literal['SYNTHETIC_IN_ATOMIC_SECTION'] = 'SYNTHETIC_IN_ATOMIC_SECTION'


class CompletionV2(StrictModel):
    event_index: int = Field(ge=0)
    operation_id: str
    status: Literal['RETURNED', 'TIMED_OUT', 'FAILED']
    local: LocalResponse | None = None
    atomic_snapshot: AtomicSnapshot | None = None
    auxiliary_snapshot: Observation | None = None


class ConcurrentOperationV2(StrictModel):
    client: LogicalClient
    operation: TypedOperation
    invocation: OperationInvocation
    completion: CompletionV2 | None = None


class ClientExecution(StrictModel):
    client_id: str
    mode: Literal['SEQUENTIAL', 'OVERLAPPING']


class Dependency(StrictModel):
    before: str
    after: str
    reason: str


class QuiescentState(StrictModel):
    observation: Observation
    captured_after_event: int = Field(ge=0)
    source: Literal['SYNTHETIC_HARNESS'] = 'SYNTHETIC_HARNESS'
    used_operation_ids: tuple[str, ...] | None = None


class OperationHistoryV2(StrictModel):
    schema_version: Literal[2] = 2
    semantics_id: Literal['ATOMIC_REFUND_LINEARIZABILITY_V1'] = 'ATOMIC_REFUND_LINEARIZABILITY_V1'
    history_id: str
    candidate_identity: str
    contract_hash: str
    fixture_id: str
    clients: tuple[ClientExecution, ...]
    setup: tuple[TypedOperation, ...]
    setup_observations: tuple[Observation, ...]
    operations: tuple[ConcurrentOperationV2, ...]
    dependencies: tuple[Dependency, ...] = ()
    synchronization: tuple[SynchronizationEvent, ...] = ()
    final_operation: TypedOperation
    final_state: QuiescentState | None = None


def from_legacy_harness(history, *, capture_verified_by_local_harness: bool = False,
                        atomic: bool = True) -> OperationHistoryV2:
    """Explicit migration of a fresh local harness result, never imported evidence."""
    if not capture_verified_by_local_harness or history.schedule.controlled is not True or history.candidate_identity not in (
        'refund-service-v1', 'test-only-split-capacity-v1'):
        raise ValueError('legacy provenance does not establish observation capture')
    if any(x.completion is None or x.completion.status != 'RETURNED' for x in history.operations):
        raise ValueError('legacy history is incomplete')
    operations = tuple(ConcurrentOperationV2(client=x.client, operation=x.operation,
        invocation=x.invocation, completion=CompletionV2(event_index=x.completion.event_index,
        operation_id=x.operation.operation_id, status='RETURNED',
        local=LocalResponse.from_observation(x.completion.observation),
        atomic_snapshot=AtomicSnapshot(observation=x.completion.observation) if atomic else None,
        auxiliary_snapshot=None if atomic else x.completion.observation)) for x in history.operations)
    return OperationHistoryV2(history_id=history.history_id, candidate_identity=history.candidate_identity,
        contract_hash=history.contract_hash, fixture_id=history.fixture_id,
        clients=tuple(ClientExecution(client_id=x, mode='SEQUENTIAL') for x in history.schedule.client_ids),
        setup=history.setup, setup_observations=history.setup_observations, operations=operations,
        synchronization=history.schedule.synchronization, final_operation=history.final_operation,
        final_state=QuiescentState(observation=history.final_observation,
            captured_after_event=max(x.completion.event_index for x in history.operations)+1))
