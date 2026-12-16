"""Session-bound projections of the existing synthetic assurance engine.

Only built-in candidate identities are accepted. The returned records are unsigned
guest evidence and never establish the local release authority.
"""
from __future__ import annotations

from copy import deepcopy
import json

from backend.app.assurance.gate import decide
from backend.app.assurance.replay import confirm
from backend.app.assurance.scopes import BASE, ENHANCED, decide_scoped
from backend.app.contracts.models import ContractApproval, TransitionContract
from backend.app.planner.synthesis import synthesize
from backend.app.verification.engine import execute


CANDIDATES = ("correct", "stale_pending", "revoke_approval")
SCOPE = BASE
SCOPES = (BASE, ENHANCED)
MAX_TRACE_BUDGET = 20
OPERATION_BUDGET = 100
MAX_EVIDENCE_BYTES = 64_000


def contract_for(base: dict, revision: dict, session_tag: str, *, approved: bool) -> TransitionContract:
    source = deepcopy(base)
    source["contract_id"] = f"guest-{session_tag}-r{revision['revision']}"
    source["change"]["activation_id"] = f"guest-r{revision['revision']}"
    source["old_policy"]["approval_limit_minor"] = revision["old_limit_minor"]
    source["new_policy"]["approval_limit_minor"] = revision["new_limit_minor"]
    for clause in source["clauses"]:
        if clause["subject"] == "pending":
            clause["rule"] = revision["pending_rule"]
    source["approval"] = {"status": "DRAFT", "approver_id": None, "approved_hash": None}
    draft = TransitionContract.model_validate_json(json.dumps(source))
    if not approved:
        return draft
    return draft.model_copy(update={"approval": ContractApproval(
        status="APPROVED", approver_id=f"guest-session-{session_tag}",
        approved_hash=draft.authority_hash())})


def evaluate(base: dict, revision: dict, session_tag: str, run_id: str,
             candidate: str, trace_budget: int, should_stop, *, scope_id: str = SCOPE) -> dict:
    if candidate not in CANDIDATES or not 0 <= trace_budget <= MAX_TRACE_BUDGET or scope_id not in SCOPES:
        raise ValueError("unsupported bounded synthetic run")
    contract = contract_for(base, revision, session_tag, approved=True)
    interaction = None
    if scope_id == ENHANCED:
        scoped, records = decide_scoped(contract, candidate, scope_id=ENHANCED,
            trace_budget=trace_budget, operation_budget=OPERATION_BUDGET,
            interaction_trace_budget=3, interaction_operation_budget=100,
            should_stop=should_stop)
        gate, decision, reason_codes, interaction = (scoped.base, scoped.decision,
                                                     scoped.reason_codes, scoped.interaction)
    else:
        gate, records = decide(contract, candidate, trace_budget=trace_budget,
                               operation_budget=OPERATION_BUDGET,
                               supplied_contract_hash=contract.authority_hash(),
                               supplied_candidate_id=candidate, should_stop=should_stop)
        decision, reason_codes = gate.decision, gate.reason_codes
    traces = []
    findings = []
    for plan, result, replay in records:
        steps = []
        for operation, expected, actual in zip(plan.operations, result.expected, result.actual):
            steps.append({"operation": operation.kind, "amount_minor": operation.amount_minor,
                          "expected": {"accepted": expected.accepted, "reason": expected.reason,
                                       "active_policy": expected.active_policy},
                          "observed": {"accepted": actual.accepted, "reason": actual.reason,
                                       "active_policy": actual.active_policy}})
        traces.append({"trace_id": plan.trace_id, "obligation": plan.obligation_id.rsplit(":", 1)[-1],
                       "status": result.status, "steps": steps,
                       "replay": replay.status if replay else None})
        for discrepancy in result.discrepancies:
            findings.append({"trace_id": plan.trace_id, "operation_index": discrepancy.operation_index,
                             "classification": discrepancy.classification,
                             "affected_fields": discrepancy.affected_fields,
                             "expected": {"accepted": discrepancy.expected.accepted,
                                          "reason": discrepancy.expected.reason},
                             "observed": {"accepted": discrepancy.actual.accepted,
                                          "reason": discrepancy.actual.reason},
                             "fingerprint": discrepancy.fingerprint,
                             "replay_status": replay.status if replay else None})
    result = {"kind": "FRESH_HOSTED_SYNTHETIC_EVIDENCE", "release_authority": False,
              "signed": False, "session_tag": session_tag, "run_id": run_id,
              "revision": revision["revision"], "contract_hash": contract.authority_hash(),
              "candidate_id": candidate, "scope_id": scope_id, "trace_budget": trace_budget,
              "operation_budget": OPERATION_BUDGET, "decision": decision,
              "reason_codes": reason_codes, "planned_traces": gate.planned_traces,
              "executed_traces": gate.executed_traces, "replay_executions": gate.replay_executions,
              "coverage": {"satisfied": [entry.__dict__ for entry in gate.satisfied],
                           "unresolved": [entry.__dict__ for entry in gate.unresolved],
                           "inapplicable": [entry.__dict__ for entry in gate.inapplicable]},
              "findings": findings, "traces": traces, "manual_replays": [],
              "interaction": None if interaction is None else {
                  "decision": interaction.decision, "executed_traces": interaction.executed_traces,
                  "replay_executions": interaction.replay_executions,
                  "entries": [{"obligation": item.obligation.id.rsplit(":", 1)[-1],
                               "status": item.status, "reason": item.reason,
                               "replay": item.replay.status if item.replay else None,
                               "diagnosis": ({"supported": item.diagnosis.supported,
                                              "unresolved": item.diagnosis.unresolved}
                                             if item.diagnosis else None)}
                              for item in interaction.entries]},
              "limitation": "Fresh bounded guest verification of a built-in synthetic candidate. Guest approval is session-scoped; this unsigned evidence cannot authorize a local or production release."}
    size = len(json.dumps(result, separators=(",", ":")).encode())
    if size > MAX_EVIDENCE_BYTES:
        raise ValueError("synthetic evidence exceeds the guest size limit")
    return result


def replay_trace(base: dict, revision: dict, session_tag: str, result: dict,
                 trace_id: str, should_stop) -> dict:
    """Rerun only a trace actually executed by this session-bound run."""
    contract = contract_for(base, revision, session_tag, approved=True)
    if result["contract_hash"] != contract.authority_hash() or result["revision"] != revision["revision"]:
        raise ValueError("stored run contract identity differs")
    stored = next((item for item in result["traces"] if item["trace_id"] == trace_id), None)
    if stored is None:
        raise ValueError("trace was not executed in this run")
    plan = next((item for item in synthesize(contract) if item.trace_id == trace_id), None)
    if plan is None:
        raise ValueError("trace plan is unavailable for this contract")
    fresh = execute(contract, plan, None if result["candidate_id"] == "correct" else result["candidate_id"],
                    should_stop=should_stop)
    steps = [{"operation": operation.kind, "amount_minor": operation.amount_minor,
              "expected": {"accepted": expected.accepted, "reason": expected.reason,
                           "active_policy": expected.active_policy},
              "observed": {"accepted": actual.accepted, "reason": actual.reason,
                           "active_policy": actual.active_policy}}
             for operation, expected, actual in zip(plan.operations, fresh.expected, fresh.actual)]
    same = fresh.status == "COMPLETE" and steps == stored["steps"]
    replay = (confirm(contract, plan, result["candidate_id"], fresh,
                      confirmations=2, execution_budget=2, should_stop=should_stop)
              if fresh.discrepancies else None)
    status = ("CONFIRMED" if same and replay and replay.status == "CONFIRMED" else
              "MATCHED" if same and replay is None else "NOT_REPRODUCED")
    return {"kind": "FRESH_HOSTED_SYNTHETIC_REPLAY", "run_id": result["run_id"],
            "revision": result["revision"], "contract_hash": result["contract_hash"],
            "candidate_id": result["candidate_id"], "scope_id": result["scope_id"],
            "trace_id": trace_id, "status": status,
            "same_observations": same, "fresh_executions": 1 + (len(replay.attempts) if replay else 0),
            "release_authority": False, "signed": False,
            "limitation": "Fresh rerun of the selected built-in synthetic trace only; no local release authority."}


def trust_graph(result: dict, current_revision: int) -> dict:
    run = result["run_id"]
    nodes = [
        {"id": f"contract:{result['contract_hash']}", "kind": "GUEST_CONTRACT",
         "label": f"Guest contract revision {result['revision']}"},
        {"id": f"candidate:{result['candidate_id']}", "kind": "BUILT_IN_CANDIDATE",
         "label": result["candidate_id"]},
        {"id": f"scope:{result['scope_id']}", "kind": "SYNTHETIC_SCOPE",
         "label": result["scope_id"]},
        {"id": f"run:{run}", "kind": "HOSTED_RUN", "label": f"Run {run}"},
        {"id": f"decision:{run}", "kind": "GUEST_RESULT",
         "label": result["decision"]},
    ]
    edges = [
        {"from": nodes[i]["id"], "to": nodes[3]["id"], "relationship": "BOUND_TO"}
        for i in (0, 1, 2)
    ] + [{"from": nodes[3]["id"], "to": nodes[4]["id"], "relationship": "CALCULATED"}]
    for finding in result["findings"]:
        identity = f"finding:{finding['fingerprint']}"
        nodes.append({"id": identity, "kind": "OBSERVED_DISCREPANCY",
                      "label": ", ".join(finding["affected_fields"])})
        edges.append({"from": nodes[3]["id"], "to": identity,
                      "relationship": "OBSERVED_IN_TRACE"})
    return {"kind": "GUEST_ADVISORY_TRUST_GRAPH", "run_id": run,
            "revision": result["revision"], "current_revision": current_revision,
            "stale": result["revision"] != current_revision,
            "release_authority": False, "nodes": nodes, "edges": edges,
            "limitation": "Graph derived from this session's fresh synthetic run records; no independent signoff or signed attestation."}
