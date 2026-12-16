"""Explicit bounded assurance contracts for local synthetic refund verification."""
from dataclasses import dataclass
from typing import Callable
from .gate import REQUIRED, GateReport, decide
from backend.app.verification.interactions import InteractionReport, evaluate_interactions

BASE = 'BASE_TRANSITION_V1'
ENHANCED = 'ENHANCED_INTERACTION_V2'


@dataclass(frozen=True)
class ScopeDefinition:
    id: str
    version: int
    grammar: str
    base_subcases: dict[str, tuple[str, ...]]
    interaction_obligations: tuple[str, ...]
    interaction_subcases: dict[str, str]
    applicability: str
    evidence: str
    trace_budget: int
    operation_budget: int
    interaction_trace_budget: int
    interaction_operation_budget: int
    adapters: tuple[str, ...]
    release_semantics: str


SCOPES = {
    BASE: ScopeDefinition(BASE, 1, 'approved refund TransitionContract v1', REQUIRED, (), {},
        'required base subcases; pending-below limit 1 may be inapplicable',
        'complete reference and SQLite observations; two fresh replays for BLOCK',
        100, 1000, 0, 0, ('sqlite-local-v1',), 'BLOCK > HOLD > PASS; bounded'),
    ENHANCED: ScopeDefinition(ENHANCED, 2, 'approved refund TransitionContract v1', REQUIRED,
        ('approval_cap','account_cap','recheck_policy'),
        {'approval_cap':'historical paid plus old approved value crosses active cap',
         'account_cap':'first account fills cap while second account old approval pays',
         'recheck_policy':'old approval exceeds new individual limit at payment'},
        'preserve approval for approval_cap; recheck and decreasing individual limit for recheck_policy; other construction failures unresolved',
        'base evidence plus complete compound traces, raw effects, predicates and fresh replays',
        100, 1000, 3, 100, ('sqlite-local-v1',), 'BLOCK > HOLD > PASS; bounded'),
}


@dataclass(frozen=True)
class ScopedReport:
    decision: str
    reason_codes: tuple[str, ...]
    scope_id: str
    scope_version: int
    contract_hash: str
    candidate_id: str
    fixture_id: str
    base: GateReport
    interaction: InteractionReport | None
    blocking: tuple[str, ...]
    unresolved: tuple[str, ...]
    operation_budget: int


def decide_scoped(contract, candidate_id: str, *, scope_id: str = BASE,
                  trace_budget: int = 100, operation_budget: int = 1000,
                  interaction_trace_budget: int = 3,
                  interaction_operation_budget: int = 100,
                  should_stop: Callable[[], bool] | None = None):
    if scope_id not in SCOPES:
        raise ValueError('unsupported assurance scope')
    base, records = decide(contract, candidate_id, trace_budget=trace_budget,
                           operation_budget=operation_budget, should_stop=should_stop)
    interaction = (evaluate_interactions(contract, candidate_id,
        trace_budget=interaction_trace_budget, operation_budget=interaction_operation_budget,
        should_stop=should_stop)
        if scope_id == ENHANCED and base.reason_codes != ('EVIDENCE_IDENTITY_MISMATCH',) else None)
    blocking = tuple(sorted(set(base.blocking + (interaction.blocking if interaction else ()))))
    unresolved = tuple(e.obligation + ':' + e.subcase for e in base.unresolved) + \
                 (interaction.unresolved if interaction else ())
    if blocking:
        decision, reasons = 'BLOCK', ('CONFIRMED_SEMANTIC_VIOLATION',)
    elif base.decision != 'PASS' or (scope_id == ENHANCED and
                                    (interaction is None or interaction.decision != 'PASS')):
        decision, reasons = 'HOLD', ('REQUIRED_EVIDENCE_INCOMPLETE',)
    else:
        decision, reasons = 'PASS', ('BOUNDED_OBLIGATIONS_SATISFIED',)
    return ScopedReport(decision, reasons, scope_id, SCOPES[scope_id].version,
        contract.authority_hash(), candidate_id, contract.fixture_id, base, interaction,
        blocking, unresolved, operation_budget), records
