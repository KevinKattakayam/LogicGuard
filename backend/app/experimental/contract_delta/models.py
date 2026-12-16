"""Typed experimental relational contracts and history identities."""
from __future__ import annotations
from typing import Literal
from pydantic import Field,model_validator
from backend.app.contracts.models import StrictModel

class RelationalDelta(StrictModel):
    schema_version: Literal[1]=1
    domain: Literal['refund','inventory']
    delta_id: str = Field(min_length=1)
    previous_contract_hash: str = Field(min_length=64,max_length=64)
    updated_contract_hash: str = Field(min_length=64,max_length=64)
    approval_provenance: Literal['AUTHOR_APPROVED_SYNTHETIC_EXPERIMENT']='AUTHOR_APPROVED_SYNTHETIC_EXPERIMENT'
    changed_obligations: tuple[str,...]
    preserved_obligations: tuple[str,...]
    added_obligations: tuple[str,...]=()
    removed_obligations: tuple[str,...]=()
    permitted_differences: tuple[str,...]
    forbidden_collateral_effects: tuple[str,...]
    observation_mapping: Literal['REFUND_BUSINESS_V1','INVENTORY_BUSINESS_V1']
    initial_correspondence: Literal['FOUR_FRESH_EMPTY_REFUND_STATES','FOUR_FRESH_ZERO_STOCK_STATES']
    supported_operation_types: tuple[str,...]
    unresolved_interpretations: tuple[str,...]=()

    @model_validator(mode='after')
    def validate_relation(self):
        if self.previous_contract_hash==self.updated_contract_hash or not self.changed_obligations:
            raise ValueError('distinct old/new contracts and an explicit change required')
        if set(self.changed_obligations)&set(self.preserved_obligations):
            raise ValueError('changed and preserved obligations overlap')
        if self.domain=='refund' and self.observation_mapping!='REFUND_BUSINESS_V1':
            raise ValueError('domain mapping mismatch')
        if self.domain=='inventory' and self.observation_mapping!='INVENTORY_BUSINESS_V1':
            raise ValueError('domain mapping mismatch')
        return self

class DeltaWitness(StrictModel):
    schema_version: Literal[1]=1
    domain: Literal['refund','inventory']
    witness_id: str
    obligation_id: str
    family: Literal['CHANGE','PRESERVATION','BOUNDARY','INTERACTION','NEGATIVE','ORACLE_AUDIT']
    operation_ids: tuple[str,...]
    expected_reference_difference: bool
    allowed_difference_from: int | None = None
    required_final_observation: bool = True

    @model_validator(mode='after')
    def validate_ids(self):
        if not self.operation_ids or len(set(self.operation_ids))!=len(self.operation_ids):
            raise ValueError('missing or duplicate operation identities')
        if self.expected_reference_difference and self.allowed_difference_from is None:
            raise ValueError('change witness needs difference boundary')
        return self
