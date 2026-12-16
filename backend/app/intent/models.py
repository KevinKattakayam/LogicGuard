"""Restricted, non-executable intent grammar and source grounding."""
from __future__ import annotations
from hashlib import sha256
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from backend.app.contracts.models import StrictModel, TransitionContract, TypedOperation


class RequirementSource(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True, strict=True)
    source_id: str = Field(min_length=1,max_length=100)
    source_type: Literal['requirement','issue','change_description','commit_message']
    version: str = Field(min_length=1,max_length=100)
    text: str = Field(min_length=1,max_length=8000)
    content_hash: str

    @model_validator(mode='after')
    def hash_matches(self):
        if self.content_hash != sha256(self.text.encode()).hexdigest():
            raise ValueError('source content hash mismatch')
        return self

    @classmethod
    def from_text(cls,source_id,source_type,version,text):
        return cls(source_id=source_id,source_type=source_type,version=version,text=text,
                   content_hash=sha256(text.encode()).hexdigest())


class SourceSpan(StrictModel):
    source_id: str
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    quote: str = Field(min_length=1,max_length=8000)


class ChangeRequest(StrictModel):
    schema_version: Literal[1] = 1
    request_id: str = Field(min_length=1,max_length=100)
    sources: tuple[RequirementSource,...] = Field(min_length=1,max_length=8)
    draft_contract: TransitionContract

    @model_validator(mode='after')
    def validate_request(self):
        if len({s.source_id for s in self.sources})!=len(self.sources):
            raise ValueError('duplicate source identity')
        if self.draft_contract.approval.status=='APPROVED':
            raise ValueError('change request must contain a draft contract')
        return self

    def verify_span(self,span: SourceSpan):
        source=next((s for s in self.sources if s.source_id==span.source_id),None)
        if source is None or span.end>len(source.text) or source.text[span.start:span.end]!=span.quote:
            raise ValueError('source span is not grounded in supplied text')


class PolicyDiff(StrictModel):
    field: str
    old: int | tuple[str,...]
    new: int | tuple[str,...]
    direction: str


class IntentHypothesis(StrictModel):
    hypothesis_id: str = Field(min_length=1,max_length=100)
    field: Literal['pending','approved']
    value: Literal['ACTIVE_POLICY','CREATION_POLICY','PRESERVE_APPROVAL','RECHECK_ON_PAYMENT']
    evidence: tuple[SourceSpan,...] = Field(min_length=1,max_length=4)
    origin: Literal['EXPLICIT','OFFLINE_TEMPLATE','MODEL_PROPOSAL','HUMAN_SELECTION']
    rationale: str = Field(max_length=500)

    @model_validator(mode='after')
    def compatible_field(self):
        allowed={'pending':{'ACTIVE_POLICY','CREATION_POLICY'},
                 'approved':{'PRESERVE_APPROVAL','RECHECK_ON_PAYMENT'}}
        if self.value not in allowed[self.field]:
            raise ValueError('hypothesis value incompatible with field')
        return self


class AmbiguityFinding(StrictModel):
    ambiguity_id: str
    field: Literal['pending','approved','aggregate','retry','terminal','authorization']
    hypothesis_ids: tuple[str,...]
    evidence: tuple[SourceSpan,...]
    consequence: str
    obligation: str
    clarification_required: bool
    status: Literal['SUPPORTED','UNSUPPORTED','CONFLICTED']


class ClarificationQuestion(StrictModel):
    ambiguity_id: str
    question: str
    options: tuple[str,...]


class DistinguishingExperiment(StrictModel):
    experiment_id: str
    field: str
    hypothesis_ids: tuple[str,...]
    operations: tuple[TypedOperation,...]
    activation_index: int
    outcomes: tuple[tuple[str,str],...]
    status: Literal['DISTINGUISHES','BOUNDED_EQUIVALENT','UNRESOLVED','UNSUPPORTED']
    reason: str
    reference_executions: int


class ContractConflict(StrictModel):
    conflict_id: str
    classification: Literal['STATIC','EXECUTABLE','UNSUPPORTED','INCOMPLETE','NO_CONFLICT_WITHIN_BOUND']
    field: str
    explanation: str
    hypothesis_ids: tuple[str,...] = ()
    experiment_id: str | None = None


class IntentAnalysisResult(StrictModel):
    schema_version: Literal[1] = 1
    request_id: str
    source_hashes: tuple[tuple[str,str],...]
    policy_diff: tuple[PolicyDiff,...]
    hypotheses: tuple[IntentHypothesis,...]
    ambiguities: tuple[AmbiguityFinding,...]
    questions: tuple[ClarificationQuestion,...]
    conflicts: tuple[ContractConflict,...]
    provider_id: str
    status: Literal['ANALYZED','NEEDS_CLARIFICATION','CONFLICTED','UNSUPPORTED']


class ApprovalRecord(StrictModel):
    schema_version: Literal[1] = 1
    request_id: str
    source_hashes: tuple[tuple[str,str],...]
    policy_hashes: tuple[str,str]
    selected_hypothesis_ids: tuple[str,...]
    resolved_ambiguity_ids: tuple[str,...]
    contract_hash: str
    contract_schema_version: int
    reviewer_id: str
    approval_event_id: str
    local_demo_identity: bool = True
    status: Literal['APPROVED','SUPERSEDED'] = 'APPROVED'
