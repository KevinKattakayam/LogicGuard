"""Version-one, harness-ordered concurrent history records."""
from typing import Literal
from pydantic import Field, model_validator
from backend.app.contracts.models import StrictModel, TypedOperation, Observation


class LogicalClient(StrictModel):
    client_id: str = Field(min_length=1)


class OperationInvocation(StrictModel):
    event_index: int = Field(ge=0)
    operation_id: str
    client_id: str


class OperationCompletion(StrictModel):
    event_index: int = Field(ge=0)
    operation_id: str
    status: Literal['RETURNED', 'TIMED_OUT', 'FAILED']
    observation: Observation | None = None
    error: str | None = None


class SynchronizationEvent(StrictModel):
    event_index: int = Field(ge=0)
    label: str
    client_id: str | None = None


class PolicyActivationEvent(StrictModel):
    operation_id: str
    from_version: str
    to_version: str
    activation_id: str


class PolicyVisibilityContract(StrictModel):
    schema_version: Literal[1] = 1
    model: Literal['ATOMIC_LINEARIZABLE'] = 'ATOMIC_LINEARIZABLE'
    overlapping_activation: Literal['EITHER_LINEARIZATION_ORDER'] = 'EITHER_LINEARIZATION_ORDER'


class ConcurrentOperation(StrictModel):
    client: LogicalClient
    operation: TypedOperation
    invocation: OperationInvocation
    completion: OperationCompletion | None = None

    @model_validator(mode='after')
    def consistent(self):
        ident = self.operation.operation_id
        if self.invocation.operation_id != ident or self.invocation.client_id != self.client.client_id:
            raise ValueError('invocation identity mismatch')
        if self.completion:
            if self.completion.operation_id != ident or self.completion.event_index <= self.invocation.event_index:
                raise ValueError('completion identity or ordering mismatch')
            if self.completion.status == 'RETURNED' and (self.completion.observation is None or
                self.completion.observation.operation_id != ident):
                raise ValueError('returned operation needs matching observation')
        return self


class ExecutionSchedule(StrictModel):
    schema_version: Literal[1] = 1
    schedule_id: str
    client_ids: tuple[str, ...]
    synchronization: tuple[SynchronizationEvent, ...] = ()
    controlled: bool = False


class OperationHistory(StrictModel):
    schema_version: Literal[1] = 1
    history_id: str
    candidate_identity: str = Field(min_length=1)
    contract_hash: str
    fixture_id: str
    visibility: PolicyVisibilityContract = PolicyVisibilityContract()
    schedule: ExecutionSchedule
    setup: tuple[TypedOperation, ...]
    setup_observations: tuple[Observation, ...]
    operations: tuple[ConcurrentOperation, ...]
    final_operation: TypedOperation
    final_observation: Observation | None
    activation: PolicyActivationEvent | None = None

    @model_validator(mode='after')
    def bounded_shape(self):
        if len(self.setup) != len(self.setup_observations):
            raise ValueError('setup observations missing')
        if self.final_operation.kind != 'OBSERVE':
            raise ValueError('final operation must observe business state')
        ids = [x.operation.operation_id for x in self.operations]
        if len(ids) != len(set(ids)) or len(self.operations) > 4:
            raise ValueError('duplicate or excessive concurrent operations')
        events = [e for x in self.operations for e in
                  (x.invocation.event_index, x.completion.event_index if x.completion else None) if e is not None]
        if len(events) != len(set(events)):
            raise ValueError('harness event indices must be unique')
        if any(x.client.client_id not in self.schedule.client_ids for x in self.operations):
            raise ValueError('undeclared logical client')
        return self


class ConcurrentObligation(StrictModel):
    obligation_id: str
    related_rules: tuple[str, ...]
    dependency: str
    initial_state: str
    operations: tuple[str, ...]
    activation_relationship: str
    numerical_constraints: str
    allowed_outcomes: str
    invariants: tuple[str, ...]
    applicability: Literal['READY', 'UNRESOLVED', 'INAPPLICABLE']
    reason: str
    state_predicate: str | None = None
    relevant_policies: tuple[str, ...] = ()
    dependency_scopes: tuple[str, ...] = ()
    client_relationship: str | None = None
    required_observations: tuple[str, ...] = ()
    required_overlap: bool = True


class ConcurrentDiscrepancy(StrictModel):
    history_id: str
    reason: str
    observed_operation_ids: tuple[str, ...]


class ScheduleReplayRecord(StrictModel):
    original_history_id: str
    replay_history_id: str | None = None
    controlled_sync_reproduced: bool = False
    result_reproduced: bool = False
    reason: str


class CheckResult(StrictModel):
    status: Literal['VALID_EXPLANATION_FOUND', 'NO_VALID_EXPLANATION_WITHIN_COMPLETE_DECLARED_SEARCH',
                    'UNRESOLVED_BUDGET', 'INCOMPLETE_HISTORY', 'UNSUPPORTED_SEMANTICS', 'INFRASTRUCTURE_ERROR',
                    'MALFORMED_HISTORY', 'MISSING_REQUIRED_OBSERVATION']
    explanation: tuple[str, ...] = ()
    states_explored: int = 0
    complete_orders_considered: int = 0
    reason: str
    precedence: tuple[tuple[str, str, str], ...] = ()
    auxiliary_excluded: tuple[str, ...] = ()
