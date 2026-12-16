"""Bounded hosted judge API. No local orchestrator, worker, database or signer imports."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe
from threading import RLock
from time import monotonic
from typing import Literal
from urllib.parse import urlparse
import json
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from backend.app.contracts.models import StrictModel
from backend.app.intent.mcap import refund_catalogue
from backend.app.intent.counterfactual import compare_interpretations
from backend.app.orchestration.simulator import simulate_policy, explore_decision_boundaries
from backend.app.orchestration.subscription_experiment import compare_membership_policies

ROOT = Path(__file__).resolve().parents[3]
BASE_CONTRACT = json.loads((ROOT / "examples/approved_contract.json").read_text())
FOUR_WORLD_PUBLIC = json.loads((Path(__file__).parent / "four_world_public.json").read_text())
RETAINED_SOURCE_SHA256 = "5e9cc8609e74e816a9c137104b59206cf2ae499d9053f3fc3767e3421efbbc79"
SESSION_SECONDS = 30 * 60
MAX_SESSIONS = 48
MAX_REVISIONS = 8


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


@dataclass
class JudgeSession:
    csrf: str = field(default_factory=lambda: token_urlsafe(24))
    expires: float = field(default_factory=lambda: monotonic() + SESSION_SECONDS)
    revisions: list[dict] = field(default_factory=lambda: [
        {"revision": 1, "old_limit_minor": 1_000_000,
         "new_limit_minor": 430_000, "pending_rule": "ACTIVE_POLICY"}
    ])
    hits: list[float] = field(default_factory=list)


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
            session = JudgeSession()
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
    app = FastAPI(title="LogicGuard Judge Reference API", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.sessions = sessions

    @app.middleware("http")
    async def boundary(request: Request, call_next):
        host = request.headers.get("host", "").split(":", 1)[0].lower()
        if host != parsed.hostname:
            return JSONResponse({"detail": "Host denied"}, status_code=403)
        length = request.headers.get("content-length", "0")
        if not length.isdigit() or int(length) > 12_000:
            return JSONResponse({"detail": "Request too large"}, status_code=413)
        if request.method not in ("GET", "HEAD", "POST"):
            return JSONResponse({"detail": "Method unavailable"}, status_code=405)
        if request.method == "POST":
            if len(await request.body()) > 12_000:
                return JSONResponse({"detail": "Request too large"}, status_code=413)
            if request.headers.get("origin") != allowed_origin:
                return JSONResponse({"detail": "Origin denied"}, status_code=403)
            if request.headers.get("content-type", "").split(";", 1)[0] != "application/json":
                return JSONResponse({"detail": "JSON required"}, status_code=415)
            try:
                session = sessions.get(request.cookies.get("lg_judge"))
            except HTTPException as exc:
                return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
            if request.headers.get("x-csrf-token") != session.csrf:
                return JSONResponse({"detail": "CSRF denied"}, status_code=403)
        response = await call_next(request)
        response.headers.update({"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY", "Cache-Control": "no-store" if request.url.path.startswith("/api/") else "no-cache",
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"})
        return response

    def current(request: Request) -> JudgeSession:
        return sessions.get(request.cookies.get("lg_judge"))

    @app.get("/healthz")
    async def health():
        return {"status": "ok", "mode": "reference-only"}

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
        response = JSONResponse({"mode": "GUEST_REFERENCE_ONLY", "csrf_token": session.csrf,
                                 "expires_in_seconds": SESSION_SECONDS})
        response.set_cookie("lg_judge", identity, httponly=True, secure=parsed.scheme == "https",
                            samesite="strict", max_age=SESSION_SECONDS, path="/api")
        return response

    @app.get("/api/hosted/state")
    async def state(request: Request):
        session = current(request)
        return {"current": session.revisions[-1], "revisions": session.revisions,
                "release_authority": False, "candidate_executed": False,
                "limitation": "Guest session state is temporary and isolated to this browser cookie."}

    @app.post("/api/hosted/policy")
    async def update_policy(payload: PolicyInput, request: Request):
        session = current(request)
        with sessions.lock:
            if len(session.revisions) >= MAX_REVISIONS:
                raise HTTPException(409, "Revision limit reached; start a fresh judge session.")
            revision = {"revision": len(session.revisions) + 1, **payload.model_dump()}
            session.revisions.append(revision)
        return {"current": revision, "release_authority": False, "approved": False}

    @app.post("/api/hosted/reset")
    async def reset(request: Request):
        session = current(request)
        with sessions.lock:
            session.revisions = JudgeSession().revisions
        return {"current": session.revisions[-1], "release_authority": False}

    @app.get("/api/changes/judge/history")
    async def history(request: Request):
        session = current(request)
        rows = []
        for revision in session.revisions:
            contract = change_for(revision)["request"]["draft_contract"]
            rows.append({"revision": revision["revision"], "created_at": "Temporary browser session",
                         "state": "DEMONSTRATION_DRAFT", "source_hashes": [],
                         "old_policy": contract["old_policy"], "new_policy": contract["new_policy"],
                         "selected_interpretations": {"pending": revision["pending_rule"]},
                         "interpretation_values": [], "contract_hash": None, "runs": []})
        return {"kind": "TEMPORARY_DEMONSTRATION_HISTORY", "current_revision": rows[-1]["revision"],
                "revisions": rows, "limitation": "Temporary guest drafts only. No approval, signed contract or candidate run was created."}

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
                "limitation": "These are historical local synthetic outcomes. The hosted API performs reference calculations only."}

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
