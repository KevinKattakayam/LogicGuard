"""Public judge API must remain reference-only and isolate temporary browsers."""
import asyncio
import httpx

from backend.app.hosted.api import FOUR_WORLD_PUBLIC, create_hosted_app
from backend.app.orchestration.platform_catalog import public_four_world_examples


def app(tmp_path):
    (tmp_path / "index.html").write_text("judge")
    return create_hosted_app(origin="http://testserver", dist=tmp_path)


async def session(client):
    response = await client.get("/api/hosted/session")
    assert response.status_code == 200
    return {"Origin": "http://testserver", "X-CSRF-Token": response.json()["csrf_token"]}


def test_reference_workflow_is_bounded_and_not_authoritative(tmp_path):
    async def run():
      hosted = app(tmp_path)
      async with httpx.AsyncClient(transport=httpx.ASGITransport(app=hosted),base_url="http://testserver") as browser:
        headers = await session(browser)
        assert (await browser.get("/readyz")).json()["status"] == "ready"
        state = (await browser.get("/api/hosted/state")).json()
        assert state["release_authority"] is False
        assert state["current"]["new_limit_minor"] == 430_000
        catalogue = (await browser.get("/api/changes/judge/mcap")).json()
        assert catalogue["candidate_executed"] is False
        assert len(catalogue["interpretations"]) == 4
        response = await browser.post("/api/changes/judge/simulate", headers=headers,
            json={"revision": 1, "amount_minor": 750_000, "pending_rule": "ACTIVE_POLICY"})
        assert response.status_code == 200
        comparison = response.json()
        assert comparison["release_authority"] is False
        assert comparison["candidate_executed"] is False
        assert comparison["cases"][0]["previous"]["accepted"] is True
        assert comparison["cases"][0]["proposed"]["accepted"] is False
        boundary = (await browser.post("/api/changes/judge/boundaries", headers=headers,
            json={"revision": 1, "pending_rule": "ACTIVE_POLICY"})).json()
        assert boundary["boundary_amount_count"] <= 6
        assert boundary["reference_world_executions"] <= 24
        assert (await browser.get("/api/hosted/evidence")).json()["candidate_executed_now"] is False
        four_world = (await browser.get("/api/hosted/four-world")).json()
        assert four_world["release_authority"] is False
        assert four_world["candidate_executed_now"] is False
        assert len(four_world["cases"]) == 4
        assert {case["case_id"] for case in four_world["cases"]} == {
            "refund_expected", "refund_reference_output", "refund_shared", "refund_observation"}
        assert "account_id" not in str(four_world) and "operation_id" not in str(four_world)
        assert (await browser.get("/api/runs/retained-block/trust-graph")).json()["stored_gate_decision"] == "BLOCK"
        assert (await browser.post("/api/runs", headers=headers, json={})).status_code == 404
        assert (await browser.post("/api/changes/judge/approval", headers=headers, json={})).status_code == 404
        assert (await browser.post("/api/evidence/inspect", headers=headers, json={})).status_code == 404
    asyncio.run(run())


def test_guest_sessions_are_isolated_and_protected(tmp_path):
    async def run():
      hosted = app(tmp_path)
      async with (httpx.AsyncClient(transport=httpx.ASGITransport(app=hosted),base_url="http://testserver") as first,
                  httpx.AsyncClient(transport=httpx.ASGITransport(app=hosted),base_url="http://testserver") as second):
        first_headers = await session(first)
        await session(second)
        payload = {"old_limit_minor": 1_000_000, "new_limit_minor": 600_000,
                   "pending_rule": "CREATION_POLICY"}
        assert (await first.post("/api/hosted/policy", json=payload, headers=first_headers)).status_code == 200
        assert (await first.get("/api/hosted/state")).json()["current"]["revision"] == 2
        assert (await first.get("/api/hosted/session")).json()["csrf_token"] == first_headers["X-CSRF-Token"]
        assert (await second.get("/api/hosted/state")).json()["current"]["revision"] == 1
        assert (await first.post("/api/hosted/policy", json=payload)).status_code == 403
        assert (await first.post("/api/hosted/policy", json=payload,
                          headers={"Origin": "https://attacker.invalid", "X-CSRF-Token": first_headers["X-CSRF-Token"]})).status_code == 403
        assert (await first.post("/api/changes/judge/simulate", headers=first_headers,
                          json={"revision": 1, "amount_minor": 750_000,
                                "pending_rule": "ACTIVE_POLICY"})).status_code == 409
        assert (await first.post("/api/hosted/policy", json={**payload, "new_limit_minor": 10_000_001},
                          headers=first_headers)).status_code == 422
        assert (await first.post("/api/hosted/policy", content=b"x" * 12_001,
                          headers={**first_headers, "Content-Type": "application/json"})).status_code == 413
        assert (await first.post("/api/hosted/reset", json={}, headers=first_headers)).status_code == 200
        assert (await first.get("/api/hosted/state")).json()["current"]["revision"] == 1
    asyncio.run(run())


def test_no_session_and_invalid_host_are_denied(tmp_path):
    async def run():
      hosted = app(tmp_path)
      async with httpx.AsyncClient(transport=httpx.ASGITransport(app=hosted),base_url="http://testserver") as browser:
        assert (await browser.get("/api/hosted/state")).status_code == 401
        assert (await browser.get("/api/hosted/four-world")).status_code == 401
        assert (await browser.get("/api/hosted/session", headers={"Host": "attacker.invalid"})).status_code == 403
        assert (await browser.get("/api/runs")).status_code == 404
    asyncio.run(run())


def test_four_world_public_projection_matches_retained_source():
    source = public_four_world_examples()
    assert FOUR_WORLD_PUBLIC["source_sha256"] == source["source_sha256"]
    assert FOUR_WORLD_PUBLIC["source_artifact"] == source["source_artifact"]
    for case in FOUR_WORLD_PUBLIC["cases"]:
        original = next(item for item in source["cases"] if item["case_id"] == case["case_id"])
        assert case["findings"] == original["findings"]
        assert case["operations"] == [
            {"kind": item["kind"], "amount_minor": item["amount_minor"]}
            for item in original["operations"]]
        for name, world in case["worlds"].items():
            retained = original["worlds"][name]
            assert world["accepted"] == retained["final_observation"]["accepted"]
            assert world["reason"] == retained["final_observation"]["reason"]
            assert world["refund_states"] == [
                item["status"] for item in retained["final_observation"]["records"]]
            assert world["ledger_entries"] == len(retained["final_observation"]["ledger"])
            assert world["property_status"] == retained["property"]["status"]
            assert world["property_violations"] == retained["property"]["violations"]
