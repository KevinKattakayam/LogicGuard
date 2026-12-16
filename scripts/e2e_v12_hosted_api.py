"""Real-HTTP acceptance of the bounded guest verifier (loopback before release)."""
from __future__ import annotations

import json
import os

import httpx


def main():
    url = os.environ["LOGICGUARD_HOSTED_TEST_URL"].rstrip("/")
    origin = url
    with httpx.Client(base_url=url, timeout=30) as first, httpx.Client(base_url=url, timeout=30) as second:
        def headers(client):
            session = client.get("/api/hosted/session")
            assert session.status_code == 200
            return {"Origin": origin, "X-CSRF-Token": session.json()["csrf_token"]}
        h1, h2 = headers(first), headers(second)
        assert first.get("/healthz").json()["mode"] == "bounded-synthetic-guest"
        assert first.get("/readyz").json()["status"] == "ready"
        assert first.post("/api/hosted/runs", headers=h1,
                          json={"revision": 1, "candidate_id": "correct"}).status_code == 409
        approval = first.post("/api/hosted/approve", headers=h1, json={"revision": 1})
        assert approval.status_code == 200 and approval.json()["release_authority"] is False
        results = []
        for candidate, budget, decision in (("correct", 20, "PASS"),
                                            ("stale_pending", 20, "BLOCK"),
                                            ("correct", 0, "HOLD")):
            response = first.post("/api/hosted/runs", headers=h1,
                                  json={"revision": 1, "candidate_id": candidate,
                                        "scope_id": "BASE_TRANSITION_V1", "trace_budget": budget})
            assert response.status_code == 200, response.text
            run = response.json()
            assert run["decision"] == decision and run["revision"] == 1
            assert run["contract_hash"] == approval.json()["contract_hash"]
            assert run["signed"] is False and run["release_authority"] is False
            report = first.get(f"/api/hosted/runs/{run['run_id']}/report")
            assert report.status_code == 200 and report.json()["run_id"] == run["run_id"]
            assert len(report.content) <= 64_000
            assert "attachment" in report.headers["content-disposition"]
            graph = first.get(f"/api/hosted/runs/{run['run_id']}/trust-graph").json()
            assert graph["run_id"] == run["run_id"] and graph["release_authority"] is False
            assert second.get(f"/api/hosted/runs/{run['run_id']}").status_code == 404
            results.append(run)
        assert results[0]["executed_traces"] == 13
        assert results[1]["findings"] and results[1]["replay_executions"] >= 2
        manual = first.post(f"/api/hosted/runs/{results[1]['run_id']}/replay", headers=h1,
                            json={"trace_id": results[1]["traces"][0]["trace_id"]})
        assert manual.status_code == 200 and manual.json()["status"] == "CONFIRMED"
        assert first.get(f"/api/hosted/runs/{results[1]['run_id']}/report").json()["manual_replays"]
        assert results[2]["executed_traces"] == 0 and results[2]["coverage"]["unresolved"]
        enhanced = first.post("/api/hosted/runs", headers=h1,
            json={"revision": 1, "candidate_id": "correct", "scope_id": "ENHANCED_INTERACTION_V2",
                  "trace_budget": 20})
        assert enhanced.status_code == 200, enhanced.text
        assert enhanced.json()["decision"] == "PASS"
        assert enhanced.json()["interaction"]["executed_traces"] >= 1
        change = first.post("/api/hosted/policy", headers=h1,
                            json={"old_limit_minor": 1_000_000, "new_limit_minor": 700_000,
                                  "pending_rule": "CREATION_POLICY"})
        assert change.status_code == 200
        assert first.get(f"/api/hosted/runs/{results[1]['run_id']}").json()["stale"] is True
        assert first.post("/api/hosted/runs", headers=h1,
                          json={"revision": 2, "candidate_id": "stale_pending"}).status_code == 409
        assert first.post("/api/hosted/approve", headers=h1, json={"revision": 1}).status_code == 409
        new_approval = first.post("/api/hosted/approve", headers=h1, json={"revision": 2})
        assert new_approval.status_code == 200
        new = first.post("/api/hosted/runs", headers=h1,
                         json={"revision": 2, "candidate_id": "stale_pending", "trace_budget": 20})
        assert new.status_code == 200
        current = new.json()
        assert current["decision"] == "PASS" and current["executed_traces"] == 14
        assert current["contract_hash"] != results[1]["contract_hash"]
        assert current["traces"][0]["steps"][-1]["expected"]["reason"] == "APPROVED"
        assert results[1]["traces"][0]["steps"][-1]["expected"]["reason"] == "APPROVAL_LIMIT"
        assert first.post("/api/hosted/runs", headers=h2,
                          json={"revision": 2, "candidate_id": "correct"}).status_code == 403
        assert first.post("/api/hosted/runs", headers=h1,
                          json={"revision": 2, "candidate_id": "external-script"}).status_code == 422
        assert first.post("/api/hosted/reset", headers=h1, json={}).status_code == 200
        assert first.get(f"/api/hosted/runs/{current['run_id']}").status_code == 404
        assert first.get("/api/hosted/state").json()["current"]["approval"] is None
        for path in ("/api/runs", "/api/auth/login", "/api/evidence/inspect", "/signing.pem", "/logicguard.db"):
            assert first.get(path).status_code in (404, 405), path
        print(json.dumps({"fresh_decisions": [row["decision"] for row in results],
                          "enhanced_scope": enhanced.json()["decision"],
                          "input_changed_decision": current["decision"],
                          "input_changed_trace_count": current["executed_traces"],
                          "session_isolation": True, "stale_revision_denied": True,
                          "manual_replay": manual.json()["status"],
                          "report_download": True, "privileged_routes_unavailable": True},
                         sort_keys=True))


if __name__ == "__main__":
    main()
