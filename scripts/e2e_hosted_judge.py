"""Real Chromium acceptance for the separate hosted judge workspace."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

from scripts.e2e_research_lab import layout_measurement


def main():
    url = os.environ.get("LOGICGUARD_HOSTED_TEST_URL", "http://127.0.0.1:8011").rstrip("/")
    output = Path(os.environ["LOGICGUARD_HOSTED_ARTIFACTS"])
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url, wait_until="networkidle", timeout=30000)
        expect(page.get_by_role("heading", name="Overview")).to_be_visible()
        expect(page.get_by_text("Guest reference session")).to_be_visible()
        expect(page.get_by_role("group", name="Previous and proposed reference decisions")).to_be_visible()
        expect(page.get_by_label("Recommended judge walkthrough")).to_be_visible()
        screens = {}
        def capture(name):
            page.evaluate("window.scrollTo(0, 0)")
            for width in (1440, 900, 390):
                page.set_viewport_size({"width": width, "height": 900})
                result = layout_measurement(page)
                assert result["document_width"] <= width and not result["offenders"], (name, result)
                path = output / f"hosted-{name}-{width}.png"
                page.screenshot(path=str(path), full_page=True)
                screens[f"{name}-{width}"] = result
            page.set_viewport_size({"width": 1440, "height": 900})
        capture("overview")

        page.get_by_role("button", name="Open Policy Studio", exact=True).click()
        expect(page.get_by_role("heading", name="Business policy studio")).to_be_visible()
        page.get_by_role("button", name="Compare reference outcomes").click()
        expect(page.get_by_label("Simulated policy outcomes")).to_be_visible()
        page.get_by_role("button", name="Explore threshold boundaries").click()
        expect(page.get_by_label("Decision boundary results")).to_be_visible()
        page.get_by_label("Proposed approval limit (₹)").fill("6000")
        page.get_by_role("button", name="Save draft revision").click()
        expect(page.get_by_text("Draft 2")).to_be_visible()
        page.get_by_role("button", name="Compare reference outcomes").click()
        expect(page.get_by_label("Simulated policy outcomes")).to_be_visible()
        page.get_by_role("button", name="Explore threshold boundaries").click()
        expect(page.get_by_label("Decision boundary results")).to_be_visible()
        capture("policy")

        page.get_by_role("button", name="Intent Review", exact=True).click()
        page.get_by_role("button", name="Compare interpretations").click()
        expect(page.get_by_label("Interpretation outcome comparison")).to_be_visible()
        page.get_by_label("Original interpretation").select_option(index=1)
        page.get_by_label("Alternative").select_option(index=2)
        page.get_by_role("button", name="Compare expectations").click()
        expect(page.get_by_label("Counterfactual reference outcomes")).to_be_visible()
        capture("intent")

        page.get_by_role("button", name="Contract Review", exact=True).click()
        expect(page.get_by_role("heading", name="Contract review")).to_be_visible()
        expect(page.get_by_text("Revision 2", exact=False).first).to_be_visible()
        capture("contract")

        page.get_by_role("button", name="Retained Evidence", exact=True).click()
        expect(page.get_by_role("heading", name="Evidence review")).to_be_visible()
        for verdict in ("PASS", "BLOCK", "HOLD"):
            expect(page.get_by_role("cell", name=verdict, exact=True)).to_be_visible()
        page.get_by_role("button", name="BLOCK · Stale pending policy").click()
        expect(page.get_by_text("13 stored synthetic traces", exact=False)).to_be_visible()
        page.get_by_role("button", name="HOLD · Unresolved intent").click()
        expect(page.get_by_text("This is a historical synthetic result", exact=False)).to_be_visible()
        record = page.get_by_label("Inspect retained record")
        record.select_option(index=1)
        expect(page.get_by_label("Selected assurance record")).to_be_visible()
        capture("evidence")

        page.get_by_role("button", name="Research Lab", exact=True).click()
        expect(page.get_by_role("heading", name="Research Lab")).to_be_visible()
        expect(page.get_by_label("Four-world policy comparison")).to_be_visible()
        page.get_by_label("Retained synthetic case").select_option("refund_shared")
        expect(page.get_by_text("Both updated worlds agree on the decision", exact=False)).to_be_visible()
        page.get_by_label("Retained synthetic case").select_option("refund_reference_output")
        expect(page.get_by_text("Updated reference and target decisions differ", exact=False)).to_be_visible()
        page.get_by_role("button", name="Compare reference outcomes").click()
        expect(page.get_by_text("7 synthetic histories", exact=False)).to_be_visible()
        expect(page.get_by_role("region", name="Research results")).to_be_visible()
        capture("research")

        assert page.request.get(url + "/healthz").json()["status"] == "ok"
        assert page.request.get(url + "/readyz").json()["status"] == "ready"
        for path in ("/api/runs", "/api/auth/login", "/api/changes/judge/approval",
                     "/api/evidence/inspect", "/api/evidence/verify", "/signing.pem", "/logicguard.db"):
            assert page.request.get(url + path).status in (404, 405), path
        assert not errors, errors
        print(json.dumps({"screenshots": len(screens), "layouts": screens,
                          "privileged_routes_unavailable": True, "console_errors": errors}, sort_keys=True), flush=True)
        browser.close()


if __name__ == "__main__":
    main()
