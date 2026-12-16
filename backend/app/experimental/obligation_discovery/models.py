"""Bounded declarative proposal and admission evidence schemas."""
from typing import Literal
from pydantic import Field, model_validator
from backend.app.contracts.models import StrictModel, TypedOperation, Observation
from backend.app.intent.models import SourceSpan


class ObligationProposal(StrictModel):
    schema_version: Literal[1] = 1
    proposal_id: str = Field(min_length=1,max_length=80)
    request_id: str = Field(min_length=1,max_length=100)
    evidence: tuple[SourceSpan,...] = Field(min_length=1,max_length=3)
    related_clauses: tuple[str,...] = Field(min_length=1,max_length=3)
    semantic_case: str = Field(min_length=1,max_length=80)
    operation_types: tuple[str,...] = Field(min_length=1,max_length=4)
    precondition: str = Field(min_length=1,max_length=40)
    policy_relationship: str = Field(min_length=1,max_length=40)
    account_relationship: str = Field(min_length=1,max_length=40)
    refund_relationship: str = Field(min_length=1,max_length=40)
    amount_minor: int | None = Field(default=None,gt=0,le=10**12)
    expected_invariant: str = Field(min_length=1,max_length=60)
    required_observations: tuple[str,...] = Field(min_length=1,max_length=3)
    claim_kind: Literal['SOURCE_EXPLICIT','APPROVED_INFERENCE','SUGGESTED_REQUIREMENT']
    claimed_gap: str = Field(min_length=1,max_length=300)
    claimed_expected_reason: str | None = Field(default=None,max_length=80)
    assumptions: tuple[str,...] = Field(default=(),max_length=4)
    unsupported_requirements: tuple[str,...] = Field(default=(),max_length=4)

    @model_validator(mode='after')
    def bounded_text(self):
        strings=(*self.related_clauses,*self.operation_types,*self.required_observations,
                 *self.assumptions,*self.unsupported_requirements)
        if any(not x or len(x)>160 for x in strings):
            raise ValueError('proposal token exceeds declared bound')
        return self


class ObligationProposalBatch(StrictModel):
    proposals: tuple[ObligationProposal,...] = Field(max_length=8)


class ProposalDecision(StrictModel):
    schema_version: Literal[1] = 1
    proposal_id: str
    status: str
    category: str
    stage: str
    reason: str
    canonical_case: str | None = None
    source_support: str | None = None
    existing_obligation_ids: tuple[str,...] = ()
    operations: tuple[TypedOperation,...] = ()
    expected: tuple[Observation,...] = ()
    reference_executions: int = 0
    claimed_expected_reason: str | None = None
    expected_reason_mismatch: bool = False
    requires_human_review: bool = True
    contract_hash: str | None = None
    source_hashes: tuple[tuple[str,str],...] = ()


class DiscoveryReport(StrictModel):
    schema_version: Literal[1] = 1
    experimental_scope: Literal['AI_OBLIGATION_DISCOVERY_EXPERIMENT_V1'] = 'AI_OBLIGATION_DISCOVERY_EXPERIMENT_V1'
    request_id: str
    contract_hash: str
    provider_id: str
    generation_mode: Literal['OFFLINE_EMPTY','SCRIPTED','LIVE_AUTHORIZED']
    decisions: tuple[ProposalDecision,...]
    signed_release_authority: Literal[False] = False
