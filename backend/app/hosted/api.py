"""Bounded hosted judge API. No local orchestrator, worker, database or signer imports."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe
from threading import BoundedSemaphore, Event, RLock
from time import monotonic
from typing import Literal
from urllib.parse import urlparse
import asyncio
import json
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from backend.app.contracts.models import StrictModel
from backend.app.intent.mcap import refund_catalogue
from backend.app.intent.counterfactual import compare_interpretations
from backend.app.orchestration.simulator import simulate_policy, explore_decision_boundaries
from backend.app.orchestration.subscription_experiment import compare_membership_policies
from backend.app.hosted.verification import (MAX_TRACE_BUDGET, SCOPE,
    contract_for, evaluate, replay_trace, trust_graph)
from backend.app.verification.engine import RunAborted

ROOT = Path(__file__).resolve().parents[3]
BASE_CONTRACT = json.loads((ROOT / "examples/approved_contract.json").read_text())
FOUR_WORLD_PUBLIC = json.loads((Path(__file__).parent / "four_world_public.json").read_text())
RETAINED_SOURCE_SHA256 = "5e9cc8609e74e816a9c137104b59206cf2ae499d9053f3fc3767e3421efbbc79"
SESSION_SECONDS = 30 * 60
MAX_SESSIONS = 48
MAX_REVISIONS = 8
MAX_RUNS = 12
RUN_DEADLINE_SECONDS = 25


class PolicyInput(StrictModel):
    old_limit_minor: int = Field(ge=100, le=10_000_000)
    new_limit_minor: int = Field(ge=100, le=10_000_000)
    pending_rule: Literal["ACTIVE_POLICY", "CREATION_POLICY"]


class SimulationInput(StrictModel):
    revision: int = Field(ge=1, le=MAX_REVISIONS)
    amount_minor: int = Field(ge=1, le=10_000_000)
    pending_rule: Literal["ACTIVE_POLICY", "CREATION_POLICY"]
    proposed_limit_minor: int | None = Field(default=None, ge=100, le=10_000_000)


class BoundaryInput(StrictModel):
    revision: int = Field(ge=1, le=MAX_REVISIONS)
    pending_rule: Literal["ACTIVE_POLICY", "CREATION_POLICY"]
    proposed_limit_minor: int | None = Field(default=None, ge=100, le=10_000_000)


class RevisionInput(StrictModel):
    revision: int = Field(ge=1, le=MAX_REVISIONS)


class RunInput(RevisionInput):
    candidate_id: Literal["correct", "stale_pending", "revoke_approval"]
    scope_id: Literal["BASE_TRANSITION_V1", "ENHANCED_INTERACTION_V2"] = SCOPE
    trace_budget: int = Field(default=MAX_TRACE_BUDGET, ge=0, le=MAX_TRACE_BUDGET)


class ReplayInput(StrictModel):
    trace_id: str = Field(min_length=1, max_length=32)


@dataclass
class JudgeSession:
    csrf: str = field(default_factory=lambda: token_urlsafe(24))
    expires: float = field(default_factory=lambda: monotonic() + SESSION_SECONDS)
    revisions: list[dict] = field(default_factory=lambda: [
        {"revision": 1, "old_limit_minor": 1_000_000,
         "new_limit_minor": 430_000, "pending_rule": "ACTIVE_POLICY", "approval": None}
    ])
    hits: list[float] = field(default_factory=list)
    tag: str = field(default_factory=lambda: token_urlsafe(12))
    runs: dict[str, dict] = field(default_factory=dict)
    active_cancel: Event | None = None
    active_run_id: str | None = None
    generation: int = 0


class SessionStore:
    def __init__(self):
        self.lock = RLock()
        self.sessions: dict[str, JudgeSession] = {}
        self.creations: list[float] = []

    def start(self) -> tuple[str, JudgeSession]:
        now = monotonic()
        with self.lock:
            self.sessions = {key: value for key, value in self.sessions.items() if value.expires > now}
            self.creations = [value for value in self.creations if now - value < 60]
            if len(self.sessions) >= MAX_SESSIONS or len(self.creations) >= 20:
                raise HTTPException(429, "Judge workspace is busy; retry shortly.")
            identity = token_urlsafe(32)
            session = JudgeSession(tag=sha256(identity.encode()).hexdigest()[:16])
            self.sessions[identity] = session
            self.creations.append(now)
            return identity, session

    def get(self, identity: str | None) -> JudgeSession:
        now = monotonic()
        with self.lock:
            session = self.sessions.get(identity or "")
            if not session or session.expires <= now:
                self.sessions.pop(identity or "", None)
                raise HTTPException(401, "Judge session ended; open a new workspace.")
            session.hits = [value for value in session.hits if now - value < 60]
            if len(session.hits) >= 120:
                raise HTTPException(429, "Request limit reached; retry in a minute.")
            session.hits.append(now)
            session.expires = now + SESSION_SECONDS
            return session


def change_for(revision: dict) -> dict:
    contract = deepcopy(BASE_CONTRACT)
    contract["contract_id"] = "hosted-reference-draft"
    contract["old_policy"]["approval_limit_minor"] = revision["old_limit_minor"]
    contract["new_policy"]["approval_limit_minor"] = revision["new_limit_minor"]
    contract["approval"] = {"status": "DRAFT", "approver_id": None, "approved_hash": None}
    for clause in contract["clauses"]:
        if clause["subject"] == "pending":
            clause["rule"] = revision["pending_rule"]
    source = "Synthetic refund threshold example; no human approval or candidate execution."
    return {"id": "judge", "revision": revision["revision"], "title": "Refund approval policy transition",
            "state": "DEMONSTRATION_DRAFT", "request": {"draft_contract": contract,
            "sources": [{"source_id": "public-synthetic-example", "text": source,
                         "content_hash": sha256(source.encode()).hexdigest()}]}}


def retained_graph() -> dict:
    source = "retained-block-summary"
    nodes = [
        {"id": "source:retained-block-summary", "kind": "RETAINED_SOURCE", "state": "PRIVATE_ORIGINAL",
         "source_record": source, "label": "Reviewed public summary of private bundle"},
        {"id": "contract:c2a2e3d7", "kind": "CONTRACT_IDENTITY", "state": "RETAINED",
         "source_record": source, "label": "Contract hash c2a2e3d7…"},
        {"id": "candidate:stale_pending", "kind": "SYNTHETIC_CANDIDATE", "state": "RETAINED",
         "source_record": source, "label": "Stale pending policy"},
        {"id": "finding:3", "kind": "CONFIRMED_FINDINGS", "state": "RETAINED",
         "source_record": source, "label": "Three findings, six replay executions"},
        {"id": "gate:BLOCK", "kind": "STORED_GATE_RESULT", "state": "RETAINED",
         "source_record": source, "label": "BLOCK · BASE_TRANSITION_V1"},
    ]
    def edge(left: str, right: str, relation: str, reason: str) -> dict:
        return {"from": left, "to": right, "relationship": relation, "state": "RETAINED",
                "source_record": source, "reason": reason}
    edges = [
        edge(nodes[0]["id"], nodes[1]["id"], "CONTAINS_CONTRACT_HASH", "The retained bundle records this contract hash."),
        edge(nodes[0]["id"], nodes[2]["id"], "IDENTIFIES_CANDIDATE", "The retained bundle names this synthetic candidate."),
        edge(nodes[0]["id"], nodes[3]["id"], "RECORDS_FINDINGS", "The retained bundle contains three findings and six replay executions."),
        edge(nodes[3]["id"], nodes[4]["id"], "SUPPORTS_STORED_RESULT", "The stored base gate reports confirmed semantic violation."),
    ]
    return {"kind": "ADVISORY_ASSURANCE_TRUST_GRAPH", "release_authority": False,
            "run_id": "retained-block", "revision": 1, "current_revision": 1,
            "stored_gate_decision": "BLOCK", "nodes": nodes, "edges": edges,
            "issues": [{"code": "PUBLIC_PACKAGE_INCOMPLETE", "source_record": source,
                        "reason": "The original bundle and signed envelope remain private; independent semantic approval is unavailable."}],
            "limitation": "Sanitized projection of one retained local synthetic BLOCK bundle; not a live run or independent attestation."}


def create_hosted_app(*, origin: str | None = None, dist: Path | None = None) -> FastAPI:
    allowed_origin = origin or os.getenv("LOGICGUARD_HOSTED_ORIGIN") or os.getenv("RENDER_EXTERNAL_URL")
    parsed = urlparse(allowed_origin or "")
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.path not in ("", "/"):
        raise ValueError("LOGICGUARD_HOSTED_ORIGIN must be one exact HTTP(S) origin")
    if parsed.scheme == "http" and parsed.hostname not in ("127.0.0.1", "localhost", "testserver"):
        raise ValueError("public judge origin requires HTTPS")
    public_dir = dist or ROOT / "frontend/hosted-dist"
    sessions = SessionStore()
    run_slots = BoundedSemaphore(1)
    app = FastAPI(title="LogicGuard Judge Synthetic API", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.sessions = sessions
    app.state.run_slots = run_slots

    class BoundaryMiddleware:
        """ASGI boundary keeps request bodies bounded while threaded runs are active."""
        def __init__(self, inner):
            self.inner = inner

        async def __call__(self, scope, receive, send):
            if scope["type"] != "http":
                return await self.inner(scope, receive, send)
            request = Request(scope, receive)
            async def deny(status, detail):
                return await JSONResponse({"detail": detail}, status_code=status)(scope, receive, send)
            host = request.headers.get("host", "").split(":", 1)[0].lower()
            if host != parsed.hostname:
                return await deny(403, "Host denied")
            length = request.headers.get("content-length", "0")
            if not length.isdigit() or int(length) > 12_000:
                return await deny(413, "Request too large")
            if request.method not in ("GET", "HEAD", "POST"):
                return await deny(405, "Method unavailable")
            downstream_receive = receive
            if request.method == "POST":
                if request.headers.get("origin") != allowed_origin:
                    return await deny(403, "Origin denied")
                if request.headers.get("content-type", "").split(";", 1)[0] != "application/json":
                    return await deny(415, "JSON required")
                chunks = bytearray()
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    chunks.extend(message.get("body", b""))
                    if len(chunks) > 12_000:
                        return await deny(413, "Request too large")
                    if not message.get("more_body", False):
                        break
                body = bytes(chunks)
                try:
                    session = sessions.get(request.cookies.get("lg_judge"))
                except HTTPException as exc:
                    return await deny(exc.status_code, exc.detail)
                if request.headers.get("x-csrf-token") != session.csrf:
                    return await deny(403, "CSRF denied")
                sent = False
                async def replay_body():
                    nonlocal sent
                    if not sent:
                        sent = True
                        return {"type": "http.request", "body": body, "more_body": False}
                    return await receive()
                downstream_receive = replay_body
            async def secured_send(message):
                if message["type"] == "http.response.start":
                    headers = list(message.get("headers", []))
                    headers.extend([
                        (b"x-content-type-options", b"nosniff"),
                        (b"referrer-policy", b"no-referrer"),
                        (b"x-frame-options", b"DENY"),
                        (b"cache-control", b"no-store" if scope["path"].startswith("/api/") else b"no-cache"),
                        (b"content-security-policy", b"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"),
                    ])
                    message["headers"] = headers
                await send(message)
            return await self.inner(scope, downstream_receive, secured_send)

    app.add_middleware(BoundaryMiddleware)

    def current(request: Request) -> JudgeSession:
        return sessions.get(request.cookies.get("lg_judge"))

    @app.get("/healthz")
    async def health():
        return {"status": "ok", "mode": "bounded-synthetic-guest"}

    @app.get("/readyz")
    async def ready():
        if not (public_dir / "index.html").is_file():
            raise HTTPException(503, "Hosted frontend unavailable")
        return {"status": "ready"}

    @app.get("/api/hosted/session")
    async def start_session(request: Request):
        identity = request.cookies.get("lg_judge")
        try:
            session = sessions.get(identity)
        except HTTPException:
            identity, session = sessions.start()
        response = JSONResponse({"mode": "GUEST_BOUNDED_SYNTHETIC", "csrf_token": session.csrf,
                                 "expires_in_seconds": SESSION_SECONDS})
        response.set_cookie("lg_judge", identity, httponly=True, secure=parsed.scheme == "https",
                            samesite="strict", max_age=SESSION_SECONDS, path="/api")
        return response

    @app.get("/api/hosted/state")
    async def state(request: Request):
        session = current(request)
        return {"current": session.revisions[-1], "revisions": session.revisions,
                "runs": [{"run_id": ident, "revision": run["revision"],
                          "candidate_id": run["candidate_id"], "scope_id": run["scope_id"],
                          "decision": run["decision"],
                          "stale": run["revision"] != session.revisions[-1]["revision"]}
                         for ident, run in session.runs.items()],
                "active_run_id": session.active_run_id, "release_authority": False,
                "limitation": "Guest approval and unsigned run evidence are temporary, session-scoped and never local release authority."}

    @app.post("/api/hosted/policy")
    async def update_policy(payload: PolicyInput, request: Request):
        session = current(request)
        with sessions.lock:
            if len(session.revisions) >= MAX_REVISIONS:
                raise HTTPException(409, "Revision limit reached; start a fresh judge session.")
            revision = {"revision": len(session.revisions) + 1, **payload.model_dump(), "approval": None}
            session.revisions.append(revision)
        return {"current": revision, "release_authority": False, "approved": False}

    @app.post("/api/hosted/reset")
    async def reset(request: Request):
        session = current(request)
        with sessions.lock:
            if session.active_cancel:
                session.active_cancel.set()
            session.revisions = JudgeSession().revisions
            session.runs.clear()
            session.generation += 1
        return {"current": session.revisions[-1], "release_authority": False}

    @app.post("/api/hosted/approve")
    async def approve(payload: RevisionInput, request: Request):
        session = current(request)
        with sessions.lock:
            revision = session.revisions[-1]
            if revision["revision"] != payload.revision:
                raise HTTPException(409, "Revision changed; review the current contract before approval.")
            contract = contract_for(BASE_CONTRACT, revision, session.tag, approved=True)
            if revision["approval"] is None:
                revision["approval"] = {"kind": "GUEST_SYNTHETIC_APPROVAL",
                    "revision": revision["revision"], "contract_hash": contract.authority_hash(),
                    "approver": "this guest session", "release_authority": False}
            return revision["approval"]

    @app.post("/api/hosted/runs")
    async def create_run(payload: RunInput, request: Request):
        session = current(request)
        if not run_slots.acquire(blocking=False):
            raise HTTPException(429, "A synthetic run is in progress; retry shortly.")
        with sessions.lock:
            revision = deepcopy(session.revisions[-1])
            if revision["revision"] != payload.revision:
                run_slots.release()
                raise HTTPException(409, "Revision changed; select the current approved contract.")
            if revision["approval"] is None:
                run_slots.release()
                raise HTTPException(409, "Approve this exact synthetic revision before running.")
            if len(session.runs) >= MAX_RUNS:
                run_slots.release()
                raise HTTPException(409, "Session run limit reached; reset the guest workspace.")
            run_id = token_urlsafe(12)
            cancel = Event()
            generation = session.generation
            session.active_cancel, session.active_run_id = cancel, run_id
        deadline = monotonic() + RUN_DEADLINE_SECONDS
        def work():
            try:
                return evaluate(BASE_CONTRACT, revision, session.tag, run_id,
                                payload.candidate_id, payload.trace_budget,
                                lambda: cancel.is_set() or monotonic() >= deadline,
                                scope_id=payload.scope_id)
            finally:
                run_slots.release()
                with sessions.lock:
                    if session.active_run_id == run_id:
                        session.active_cancel, session.active_run_id = None, None
        try:
            result = await asyncio.to_thread(work)
        except RunAborted as exc:
            raise HTTPException(409, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        with sessions.lock:
            if generation != session.generation or cancel.is_set() or session.expires <= monotonic():
                raise HTTPException(409, "Session changed or expired; run evidence was discarded.")
            session.runs[run_id] = result
            stale = result["revision"] != session.revisions[-1]["revision"]
        return JSONResponse({**result, "stale": stale})

    @app.post("/api/hosted/runs/cancel")
    async def cancel_run(request: Request):
        session = current(request)
        with sessions.lock:
            if not session.active_cancel:
                return {"cancelled": False, "reason": "No active synthetic run"}
            session.active_cancel.set()
            return {"cancelled": True, "run_id": session.active_run_id}

    def session_run(session: JudgeSession, run_id: str) -> dict:
        result = session.runs.get(run_id)
        if result is None:
            raise HTTPException(404, "Run is unavailable in this guest session.")
        return result

    @app.get("/api/hosted/runs/{run_id}")
    async def read_run(run_id: str, request: Request):
        session = current(request)
        result = session_run(session, run_id)
        return {**result, "stale": result["revision"] != session.revisions[-1]["revision"]}

    @app.get("/api/hosted/runs/{run_id}/trust-graph")
    async def read_graph(run_id: str, request: Request):
        session = current(request)
        return trust_graph(session_run(session, run_id), session.revisions[-1]["revision"])

    @app.get("/api/hosted/runs/{run_id}/report")
    async def download_report(run_id: str, request: Request):
        session = current(request)
        result = session_run(session, run_id)
        body = json.dumps({**result, "stale": result["revision"] != session.revisions[-1]["revision"]},
                          sort_keys=True, separators=(",", ":")).encode()
        return Response(body, media_type="application/json", headers={
            "Content-Disposition": f'attachment; filename="logicguard-guest-{run_id}.json"',
            "X-Content-Type-Options": "nosniff"})

    @app.post("/api/hosted/runs/{run_id}/replay")
    async def rerun_trace(run_id: str, payload: ReplayInput, request: Request):
        session = current(request)
        result = session_run(session, run_id)
        if not run_slots.acquire(blocking=False):
            raise HTTPException(429, "A synthetic run is in progress; retry shortly.")
        with sessions.lock:
            if session.runs.get(run_id) is not result:
                run_slots.release()
                raise HTTPException(409, "Run is no longer available in this session.")
            if len(result["manual_replays"]) >= 3:
                run_slots.release()
                raise HTTPException(409, "Replay limit reached for this guest run.")
            revision = deepcopy(next((item for item in session.revisions
                                      if item["revision"] == result["revision"]), None))
            if revision is None or revision["approval"] is None:
                run_slots.release()
                raise HTTPException(409, "Bound guest contract approval is unavailable.")
            cancel = Event()
            generation = session.generation
            session.active_cancel, session.active_run_id = cancel, run_id
        deadline = monotonic() + RUN_DEADLINE_SECONDS
        def work():
            try:
                return replay_trace(BASE_CONTRACT, revision, session.tag, result,
                                    payload.trace_id,
                                    lambda: cancel.is_set() or monotonic() >= deadline)
            finally:
                run_slots.release()
                with sessions.lock:
                    if session.active_run_id == run_id:
                        session.active_cancel, session.active_run_id = None, None
        try:
            replay = await asyncio.to_thread(work)
        except RunAborted as exc:
            raise HTTPException(409, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        with sessions.lock:
            if generation != session.generation or cancel.is_set() or session.expires <= monotonic():
                raise HTTPException(409, "Session changed or expired; replay was discarded.")
            result["manual_replays"].append(replay)
        return replay

    @app.get("/api/changes/judge/history")
    async def history(request: Request):
        session = current(request)
        rows = []
        for revision in session.revisions:
            contract = change_for(revision)["request"]["draft_contract"]
            rows.append({"revision": revision["revision"], "created_at": "Temporary browser session",
                         "state": "DEMONSTRATION_APPROVED" if revision["approval"] else "DEMONSTRATION_DRAFT", "source_hashes": [],
                         "old_policy": contract["old_policy"], "new_policy": contract["new_policy"],
                         "selected_interpretations": {"pending": revision["pending_rule"]},
                         "interpretation_values": [{"field": "pending", "hypothesis_id": "guest-selected-pending",
                                                     "value": revision["pending_rule"]}],
                         "contract_hash": revision["approval"]["contract_hash"] if revision["approval"] else None,
                         "runs": [{"id": ident, "state": "COMPLETE", "decision": run["decision"],
                                   "scope_id": run["scope_id"]} for ident, run in session.runs.items()
                                  if run["revision"] == revision["revision"]]})
        return {"kind": "TEMPORARY_DEMONSTRATION_HISTORY", "current_revision": rows[-1]["revision"],
                "revisions": rows, "limitation": "Guest approvals and runs are session-scoped synthetic records; no authenticated local signoff or signed release evidence is created."}

    @app.get("/api/changes/judge/mcap")
    async def clarification(request: Request):
        return refund_catalogue(change_for(current(request).revisions[-1]))

    @app.get("/api/changes/judge/mcap/counterfactual")
    async def counterfactual(request: Request, original: str, alternative: str):
        catalogue = refund_catalogue(change_for(current(request).revisions[-1]))
        try:
            return compare_interpretations(catalogue, original, alternative)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/api/changes/judge/simulate")
    async def simulate(payload: SimulationInput, request: Request):
        session = current(request)
        revision = session.revisions[-1]
        if payload.revision != revision["revision"]:
            raise HTTPException(409, "Revision changed; reload the policy comparison.")
        return simulate_policy(change_for(revision), payload.amount_minor, payload.pending_rule,
                               payload.proposed_limit_minor)

    @app.post("/api/changes/judge/boundaries")
    async def boundaries(payload: BoundaryInput, request: Request):
        session = current(request)
        revision = session.revisions[-1]
        if payload.revision != revision["revision"]:
            raise HTTPException(409, "Revision changed; reload the boundary comparison.")
        return explore_decision_boundaries(change_for(revision), payload.pending_rule,
                                           payload.proposed_limit_minor)

    @app.get("/api/platform/research-cases/subscription")
    async def subscription(request: Request, previous_grace_days: int = 7, proposed_grace_days: int = 2,
                     existing_rule: Literal["ACTIVE_POLICY", "CREATION_POLICY"] = "ACTIVE_POLICY"):
        current(request)
        if not (0 <= previous_grace_days <= 30 and 0 <= proposed_grace_days <= 30):
            raise HTTPException(422, "Grace days outside supported range")
        return compare_membership_policies(previous_grace_days, proposed_grace_days, existing_rule)

    @app.get("/api/hosted/evidence")
    async def evidence(request: Request):
        current(request)
        return {"kind": "SANITIZED_RETAINED_SYNTHETIC_SUMMARY", "release_authority": False,
                "candidate_executed_now": False, "source_sha256": RETAINED_SOURCE_SHA256,
                "source_availability": "Original local evidence retained privately; only this reviewed summary is public.",
                "results": [
                    {"scenario": "Correct synthetic candidate", "decision": "PASS", "provenance": "Previously accepted V10 local journey"},
                    {"scenario": "Stale pending policy", "decision": "BLOCK", "provenance": "Retained local V10.1 browser evidence bundle", "reason": "CONFIRMED_SEMANTIC_VIOLATION", "executed_traces": 13, "replay_executions": 6},
                    {"scenario": "Unresolved intent", "decision": "HOLD", "provenance": "Previously accepted V10 local journey"}],
                "limitation": "These are historical local synthetic outcomes. Fresh hosted guest runs are separate unsigned evidence in the Verification workspace."}

    @app.get("/api/hosted/research")
    async def research(request: Request):
        current(request)
        return {"kind": "CURATED_RETAINED_RESEARCH_SUMMARY", "release_authority": False,
                "rows": [
                    {"study": "Matched synthetic comparison", "provenance": "Author-created synthetic cases",
                     "finding": "At budget three, fixed relevant selection recognized 8/8 authored target-fault runs; delta-directed recognized 6/8.",
                     "limitation": "Different operation counts; no production detection rate or novelty proof.",
                     "source": "docs/OARCDA_MATCHED_COMPARISON.md"},
                    {"study": "Oracle-audited ablation", "provenance": "Author-created identical histories",
                     "finding": "16/16 target-fault rows recognized with zero false positives in the authored matrix.",
                     "limitation": "Twelve target-correct rows remained unresolved; no general accuracy claim.",
                     "source": "docs/OARCDA_MATCHED_COMPARISON.md"},
                    {"study": "Retrospective Oscar case", "provenance": "Owner-run external direct API-level case",
                     "finding": "One candidate scenario, two repeat observations; zero LogicGuard-attributable external detections.",
                     "limitation": "No independent semantic approval; supporting private evidence is unavailable here.",
                     "source": "docs/V2E1_R1_PUBLICATION_SUMMARY.md"}],
                "limitation": "Retained reports are advisory and cannot authorize release."}

    @app.get("/api/hosted/four-world")
    async def four_world(request: Request):
        current(request)
        return FOUR_WORLD_PUBLIC

    @app.get("/api/runs/retained-block/trust-graph")
    async def graph(request: Request):
        current(request)
        return retained_graph()

    if (public_dir / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=public_dir / "assets"), name="assets")

    @app.get("/")
    async def index():
        if not (public_dir / "index.html").is_file():
            raise HTTPException(503, "Hosted frontend unavailable")
        return FileResponse(public_dir / "index.html")

    return app


app = create_hosted_app() if (os.getenv("LOGICGUARD_HOSTED_ORIGIN") or os.getenv("RENDER_EXTERNAL_URL")) else None
