"""Versioned experimental policy-history and observation types."""
from typing import Literal
from pydantic import Field, model_validator
from backend.app.contracts.models import StrictModel, PolicySnapshot, TransitionContract, TypedOperation
from backend.app.contracts.validation import require_authority


class TransitionEdge(StrictModel):
    source: str
    target: str
    kind: Literal['ACTIVATE', 'ROLLBACK']


class PolicyHistorySpec(StrictModel):
    schema_version: Literal[1] = 1
    semantics_id: Literal['EXPERIMENTAL_POLICY_CONFIGURATION_HISTORY_V1'] = 'EXPERIMENTAL_POLICY_CONFIGURATION_HISTORY_V1'
    base_contract: TransitionContract
    third_policy: PolicySnapshot
    edges: tuple[TransitionEdge, ...]
    fixture_id: Literal['empty-v1'] = 'empty-v1'
    signed_release_authority: Literal[False] = False

    @model_validator(mode='after')
    def validate_spec(self):
        require_authority(self.base_contract)
        versions = (self.base_contract.old_policy.version, self.base_contract.new_policy.version,
                    self.third_policy.version)
        if len(set(versions)) != 3 or len({p.content_hash() for p in self.policies}) != 3:
            raise ValueError('three distinct immutable policy identities and contents required')
        if not self.edges or len(set((e.source,e.target,e.kind) for e in self.edges)) != len(self.edges):
            raise ValueError('transition edges missing or duplicated')
        if any(e.source not in versions or e.target not in versions or e.source == e.target for e in self.edges):
            raise ValueError('transition references unknown or identical policies')
        return self

    @property
    def policies(self):
        return (self.base_contract.old_policy, self.base_contract.new_policy, self.third_policy)

    def policy(self, version: str) -> PolicySnapshot:
        for p in self.policies:
            if p.version == version:
                return p
        raise ValueError('unknown policy identity')


class UnresolvedPolicyInterpretation(StrictModel):
    """Inspection-only ambiguity; deliberately cannot be passed to the executor."""
    schema_version: Literal[1] = 1
    requirement_id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    missing_semantics: tuple[str, ...] = Field(min_length=1)
    status: Literal['REQUIRES_CLARIFICATION'] = 'REQUIRES_CLARIFICATION'
    signed_release_authority: Literal[False] = False


class PolicyActivationEvent(StrictModel):
    event_id: str = Field(min_length=1, max_length=80)
    from_policy: str
    to_policy: str
    kind: Literal['ACTIVATE', 'ROLLBACK']


class HistoryStep(StrictModel):
    step_id: str = Field(min_length=1, max_length=80)
    operation: TypedOperation | None = None
    activation: PolicyActivationEvent | None = None

    @model_validator(mode='after')
    def one_action(self):
        if (self.operation is None) == (self.activation is None):
            raise ValueError('exactly one operation or activation required')
        if self.operation is not None and self.operation.kind == 'ACTIVATE':
            raise ValueError('activation requires explicit policy event')
        return self


class PolicyHistory(StrictModel):
    schema_version: Literal[1] = 1
    history_id: str
    spec_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    fixture_id: Literal['empty-v1'] = 'empty-v1'
    steps: tuple[HistoryStep, ...] = Field(min_length=1, max_length=24)

    @model_validator(mode='after')
    def unique_events(self):
        ids = [s.step_id for s in self.steps]
        ids += [s.operation.operation_id for s in self.steps if s.operation]
        ids += [s.activation.event_id for s in self.steps if s.activation]
        if len(ids) != len(set(ids)):
            raise ValueError('step, operation and activation event identities must be unique')
        return self


class ActivationRecord(StrictModel):
    event_id: str
    from_policy: str
    to_policy: str
    kind: Literal['ACTIVATE', 'ROLLBACK']
    policy_content_hash: str


class RefundRecord(StrictModel):
    refund_id: str
    account_id: str
    amount_minor: int
    status: Literal['PENDING', 'APPROVED', 'REJECTED', 'PAID']
    creation_policy: str
    creation_activation: str
    approval_policy: str | None = None
    approval_activation: str | None = None
    payout_policy: str | None = None
    payout_activation: str | None = None


class Settlement(StrictModel):
    refund_id: str
    account_id: str
    amount_minor: int
    payout_policy: str
    payout_activation: str


class TemporalObservation(StrictModel):
    step_id: str
    accepted: bool
    reason: str
    active_policy: str
    active_policy_hash: str
    active_activation: str
    activation_history: tuple[ActivationRecord, ...]
    records: tuple[RefundRecord, ...]
    ledger: tuple[Settlement, ...]


class TemporalRun(StrictModel):
    schema_version: Literal[1] = 1
    experimental_scope: Literal['MULTI_POLICY_HISTORY_EXPERIMENT_V1'] = 'MULTI_POLICY_HISTORY_EXPERIMENT_V1'
    spec_hash: str
    history_hash: str
    fixture_id: str
    candidate_identity: str
    mode: str
    status: Literal['MATCH', 'DISCREPANCY', 'UNRESOLVED']
    first_discrepancy: int | None
    expected: tuple[TemporalObservation, ...]
    actual: tuple[TemporalObservation, ...]
    replay: tuple[tuple[TemporalObservation, ...], ...] = ()
    unresolved_reason: str | None = None
    candidate_steps: int = 0
    reference_steps: int = 0
    replay_steps: int = 0
    seconds: float = 0.0
    signed_release_authority: Literal[False] = False
