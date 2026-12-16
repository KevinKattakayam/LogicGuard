"""Version 3 inventory outcome property over observed pre/post state and response.

This is separate from the inventory reference and SQLite target decision logic.
"""
from __future__ import annotations
from dataclasses import dataclass
import json
from typing import Literal
from pydantic import ValidationError
from backend.app.experimental.cross_domain.models import InventoryOperation, InventoryObservation

CompletionRule = Literal['STRICT_REJECTION', 'IDEMPOTENT_SUCCESS']

@dataclass(frozen=True)
class OutcomeResult:
    version: int
    rule: CompletionRule
    status: Literal['SATISFIED','VIOLATED','NOT_APPLICABLE','UNRESOLVED']
    violations: tuple[str,...]
    unresolved: tuple[str,...]
    checked: int


def _state(obs: InventoryObservation):
    return (obs.reservations, obs.stock, obs.shipments)


def _reservation(obs: InventoryObservation, rid: str | None):
    return next((r for r in obs.reservations if r.reservation == rid), None)


def check_outcomes(operations: tuple[InventoryOperation,...], observations: tuple[InventoryObservation | dict | None,...],
                   rule: CompletionRule = 'STRICT_REJECTION') -> OutcomeResult:
    if rule not in ('STRICT_REJECTION','IDEMPOTENT_SUCCESS'):
        raise ValueError('unsupported completion rule')
    if not operations or len(operations) != len(observations):
        return OutcomeResult(3,rule,'UNRESOLVED',(),('missing or unpaired observations',),0)
    violations: set[str] = set(); prior: InventoryObservation | None = None; checked=0
    for index,(op,raw) in enumerate(zip(operations,observations)):
        try:
            obs = raw if isinstance(raw,InventoryObservation) else InventoryObservation.model_validate_json(json.dumps(raw))
        except (ValidationError,TypeError,ValueError):
            return OutcomeResult(3,rule,'UNRESOLVED',tuple(sorted(violations)),(f'missing or invalid observation at {index}',),checked)
        if obs.operation_id != op.operation_id or not obs.reason:
            return OutcomeResult(3,rule,'UNRESOLVED',tuple(sorted(violations)),(f'identity or response missing at {index}',),checked)
        if op.kind in ('COMPLETE','FULFILL'):
            checked += 1
            previous = _reservation(prior,op.reservation) if prior else None
            current = _reservation(obs,op.reservation)
            if prior is None:
                return OutcomeResult(3,rule,'UNRESOLVED',tuple(sorted(violations)),(f'pre-state missing at {index}',),checked)
            if not obs.accepted and _state(obs) != _state(prior):
                violations.add('REJECTED_OPERATION_EFFECT')
            if op.kind == 'COMPLETE':
                ready = previous is not None and previous.owner == op.owner and previous.status == 'PARTIAL' and previous.fulfilled == previous.quantity
                repeated = previous is not None and previous.owner == op.owner and previous.status == 'COMPLETED'
                if ready:
                    if not obs.accepted or obs.reason != 'COMPLETED' or current is None or current.model_dump() != previous.model_copy(update={'status':'COMPLETED'}).model_dump() or obs.stock != prior.stock or obs.shipments != prior.shipments or len(obs.reservations) != len(prior.reservations):
                        violations.add('COMPLETE_REQUIRED_EFFECT_OR_RESPONSE')
                elif repeated and rule == 'IDEMPOTENT_SUCCESS':
                    if not obs.accepted or obs.reason != 'COMPLETED' or _state(obs) != _state(prior):
                        violations.add('COMPLETE_IDEMPOTENT_RESPONSE_OR_EFFECT')
                elif obs.accepted:
                    violations.add('COMPLETE_UNAUTHORIZED_RESPONSE')
            elif obs.accepted:
                if previous is None or current is None or op.quantity is None or op.shipment is None or previous.owner != op.owner or previous.status not in ('CONFIRMED','PARTIAL') or op.quantity > previous.quantity-previous.fulfilled or current.fulfilled != previous.fulfilled+op.quantity or not any(s.shipment == op.shipment and s.reservation == op.reservation and s.quantity == op.quantity for s in obs.shipments if s not in prior.shipments):
                    violations.add('FULFILL_REQUIRED_EFFECT_OR_AUTHORIZATION')
        prior=obs
    if violations: status='VIOLATED'
    elif checked: status='SATISFIED'
    else: status='NOT_APPLICABLE'
    return OutcomeResult(3,rule,status,tuple(sorted(violations)),(),checked)
