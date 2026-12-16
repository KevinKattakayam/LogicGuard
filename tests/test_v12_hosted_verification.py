"""Hosted guest identity and existing-engine semantic consistency."""
import asyncio
import json

import httpx
import pytest

from backend.app.assurance.gate import decide
from backend.app.assurance.scopes import decide_scoped
from backend.app.hosted.api import BASE_CONTRACT, create_hosted_app
from backend.app.hosted.verification import contract_for, evaluate, replay_trace, trust_graph
from backend.app.verification.engine import RunAborted
from fastapi import HTTPException, Request
from threading import Event


def revision(new_limit=430_000, pending="ACTIVE_POLICY"):
    return {"revision": 1, "old_limit_minor": 1_000_000,
            "new_limit_minor": new_limit, "pending_rule": pending, "approval": None}


def test_hosted_engine_is_local_engine_with_exact_binding():
    current = revision()
    contract = contract_for(BASE_CONTRACT, current, "session-one", approved=True)
    for candidate, budget, decision in (("correct", 20, "PASS"),
                                        ("stale_pending", 20, "BLOCK"),
                                        ("correct", 0, "HOLD")):
        hosted = evaluate(BASE_CONTRACT, current, "session-one", "run-1", candidate,
                          budget, lambda: False)
        local, records = decide(contract, candidate, trace_budget=budget,
                                operation_budget=100)
        assert hosted["decision"] == local.decision == decision
        assert hosted["contract_hash"] == local.contract_hash
        assert hosted["executed_traces"] == local.executed_traces == len(records)
        assert hosted["replay_executions"] == local.replay_executions
        assert hosted["revision"] == 1 and hosted["session_tag"] == "session-one"
        assert hosted["candidate_id"] == candidate
        assert hosted["scope_id"] == "BASE_TRANSITION_V1"
        assert hosted["signed"] is False and hosted["release_authority"] is False
        assert len(json.dumps(hosted).encode()) < 64_000
        graph = trust_graph(hosted, 2)
        assert graph["run_id"] == hosted["run_id"] and graph["stale"] is True


def test_supported_input_changes_observations_coverage_and_decision():
    before = evaluate(BASE_CONTRACT, revision(), "session-one", "first",
                      "stale_pending", 20, lambda: False)
    after = evaluate(BASE_CONTRACT, revision(700_000, "CREATION_POLICY"),
                     "session-one", "second", "stale_pending", 20, lambda: False)
    assert before["decision"] == "BLOCK" and after["decision"] == "PASS"
    assert before["contract_hash"] != after["contract_hash"]
    assert before["executed_traces"] == 13 and after["executed_traces"] == 14
    assert before["traces"][0]["steps"][-1]["expected"]["reason"] == "APPROVAL_LIMIT"
    assert after["traces"][0]["steps"][-1]["expected"]["reason"] == "APPROVED"
    replay = replay_trace(BASE_CONTRACT, revision(), "session-one", before,
                          before["traces"][0]["trace_id"], lambda: False)
    assert replay["status"] == "CONFIRMED" and replay["fresh_executions"] == 3
    with pytest.raises(RunAborted):
        evaluate(BASE_CONTRACT, revision(), "session-one", "cancelled", "correct", 20,
                 lambda: True)


def test_enhanced_scope_uses_existing_interaction_engine():
    current = revision()
    contract = contract_for(BASE_CONTRACT, current, "session-one", approved=True)
    hosted = evaluate(BASE_CONTRACT, current, "session-one", "enhanced", "correct", 20,
                      lambda: False, scope_id="ENHANCED_INTERACTION_V2")
    local, _ = decide_scoped(contract, "correct", scope_id="ENHANCED_INTERACTION_V2",
                             trace_budget=20, operation_budget=100,
                             interaction_trace_budget=3, interaction_operation_budget=100)
    assert hosted["scope_id"] == "ENHANCED_INTERACTION_V2"
    assert hosted["decision"] == local.decision == "PASS"
    assert hosted["interaction"]["decision"] == local.interaction.decision
    assert hosted["interaction"]["executed_traces"] == local.interaction.executed_traces


def test_guest_approval_revision_and_session_access(tmp_path):
    (tmp_path / "index.html").write_text("judge")
    app = create_hosted_app(origin="http://testserver", dist=tmp_path)

    async def check():
        transport = httpx.ASGITransport(app=app)
        async with (httpx.AsyncClient(transport=transport, base_url="http://testserver") as first,
                    httpx.AsyncClient(transport=transport, base_url="http://testserver") as second):
            first_token = (await first.get("/api/hosted/session")).json()["csrf_token"]
            second_token = (await second.get("/api/hosted/session")).json()["csrf_token"]
            first_headers = {"Origin": "http://testserver", "X-CSRF-Token": first_token}
            assert (await first.post("/api/hosted/approve", headers=first_headers,
                    json={"revision": 1})).status_code == 200
            assert (await first.get("/api/hosted/state")).json()["current"]["approval"] is not None
            assert (await second.get("/api/hosted/state")).json()["current"]["approval"] is None
            assert (await first.post("/api/hosted/policy", headers=first_headers,
                json={"old_limit_minor": 1_000_000, "new_limit_minor": 700_000,
                      "pending_rule": "CREATION_POLICY"})).status_code == 200
            assert (await first.post("/api/hosted/approve", headers=first_headers,
                    json={"revision": 1})).status_code == 409
            assert (await first.get("/api/hosted/state")).json()["current"]["approval"] is None
            assert (await first.post("/api/hosted/approve", headers={
                "Origin": "http://testserver", "X-CSRF-Token": second_token},
                json={"revision": 2})).status_code == 403
            assert (await first.post("/api/hosted/approve", headers=first_headers,
                    json={"revision": 2})).status_code == 200
            assert (await first.post("/api/hosted/reset", headers=first_headers,
                    json={})).status_code == 200
            state = (await first.get("/api/hosted/state")).json()
            assert state["current"]["revision"] == 1
            assert state["current"]["approval"] is None
            assert state["runs"] == []
    asyncio.run(check())


def test_global_run_slot_and_cancellation_control(tmp_path):
    """The route denies a second run, and cancellation signals the active run."""
    from backend.app.hosted import api as module
    (tmp_path / "index.html").write_text("judge")
    app = create_hosted_app(origin="http://testserver", dist=tmp_path)
    identity, session = app.state.sessions.start()
    request = Request({"type": "http", "method": "POST", "path": "/api/hosted/runs",
                       "headers": [(b"cookie", f"lg_judge={identity}".encode())]})
    run = next(route.endpoint for route in app.routes if route.path == "/api/hosted/runs")
    cancel = next(route.endpoint for route in app.routes if route.path == "/api/hosted/runs/cancel")

    async def check():
        payload = module.RunInput(revision=1, candidate_id="correct")
        app.state.run_slots.acquire()
        try:
            with pytest.raises(HTTPException) as busy:
                await run(payload, request)
            assert busy.value.status_code == 429
        finally:
            app.state.run_slots.release()
        session.active_cancel = Event()
        session.active_run_id = "bounded-run"
        assert (await cancel(request))["cancelled"] is True
        assert session.active_cancel.is_set()
    asyncio.run(check())


def test_guest_session_expiration_removes_approval_and_runs(tmp_path):
    (tmp_path / "index.html").write_text("judge")
    app = create_hosted_app(origin="http://testserver", dist=tmp_path)
    identity, session = app.state.sessions.start()
    session.revisions[0]["approval"] = {"contract_hash": "synthetic-only"}
    session.runs["old-run"] = {"decision": "PASS"}
    session.expires = 0
    with pytest.raises(HTTPException) as expired:
        app.state.sessions.get(identity)
    assert expired.value.status_code == 401
    assert identity not in app.state.sessions.sessions


def test_run_response_marks_revision_changed_during_execution(tmp_path, monkeypatch):
    from backend.app.hosted import api as module
    (tmp_path / "index.html").write_text("judge")
    app = create_hosted_app(origin="http://testserver", dist=tmp_path)
    identity, session = app.state.sessions.start()
    session.revisions[0]["approval"] = {"contract_hash": "guest-contract"}
    request = Request({"type": "http", "method": "POST", "path": "/api/hosted/runs",
                       "headers": [(b"cookie", f"lg_judge={identity}".encode())]})
    run = next(route.endpoint for route in app.routes if route.path == "/api/hosted/runs")
    def delayed_evaluation(*args, **kwargs):
        with app.state.sessions.lock:
            session.revisions.append({**revision(700_000), "revision": 2, "approval": None})
        return {"revision": 1, "run_id": "pending-run"}

    monkeypatch.setattr(module, "evaluate", delayed_evaluation)
    async def run_inline(work):
        return work()
    monkeypatch.setattr(module.asyncio, "to_thread", run_inline)

    response = asyncio.run(run(module.RunInput(revision=1, candidate_id="correct"), request))
    assert json.loads(response.body)["stale"] is True
    assert len(session.runs) == 1
    assert next(iter(session.runs.values()))["revision"] == 1
    assert session.revisions[-1]["approval"] is None
