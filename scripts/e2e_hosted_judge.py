"""Real Chromium acceptance for the bounded hosted synthetic workspace."""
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
        expect(page.get_by_text("Guest synthetic session")).to_be_visible()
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
        expect(page.get_by_text("Revision 2", exact=False).first).to_be_visible()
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
        page.get_by_role("button", name="Approve this synthetic revision").click()
        expect(page.get_by_text("Guest approval binds only this browser session", exact=False)).to_be_visible()
        expect(page.get_by_text("Revision 2 · DEMONSTRATION_APPROVED", exact=False).first).to_be_visible()
        capture("contract")

        page.get_by_role("button", name="Verification", exact=True).click()
        expect(page.get_by_role("heading", name="Verification workspace")).to_be_visible()
        page.get_by_role("button", name="Run fresh verification").click()
        expect(page.get_by_label("Fresh run decision").get_by_text("PASS", exact=True)).to_be_visible()
        expect(page.get_by_label("Session Trust Graph")).to_be_visible()
        with page.expect_download() as transfer:
            page.get_by_role("button", name="Download unsigned JSON evidence").click()
        assert transfer.value.suggested_filename.startswith("logicguard-guest-")
        page.get_by_label("Built-in candidate").select_option("stale_pending")
        page.get_by_role("button", name="Run fresh verification").click()
        expect(page.get_by_label("Fresh run decision").get_by_text("BLOCK", exact=True)).to_be_visible()
        expect(page.get_by_label("Observed discrepancies")).to_be_visible()
        page.get_by_role("button", name="Replay selected synthetic trace").click()
        expect(page.get_by_text("Fresh synthetic trace replay: confirmed", exact=False)).to_be_visible()
        capture("verification")
        page.get_by_label("Built-in candidate").select_option("correct")
        page.get_by_label("Trace budget").select_option("0")
        page.get_by_role("button", name="Run fresh verification").click()
        expect(page.get_by_label("Fresh run decision").get_by_text("HOLD", exact=True)).to_be_visible()
        page.get_by_label("Assurance scope").select_option("ENHANCED_INTERACTION_V2")
        page.get_by_label("Trace budget").select_option("20")
        page.get_by_role("button", name="Run fresh verification").click()
        expect(page.get_by_label("Enhanced interaction evidence")).to_be_visible()
        page.get_by_role("button", name="Contract Review", exact=True).click()
        expect(page.get_by_text("Revision 2 · DEMONSTRATION_APPROVED · 4 runs", exact=False)).to_be_visible()

        page.get_by_role("button", name="Retained Evidence", exact=True).click()
        expect(page.get_by_role("heading", name="Evidence review")).to_be_visible()
        for verdict in ("PASS", "BLOCK", "HOLD"):
            expect(page.get_by_role("cell", name=verdict, exact=True)).to_be_visible()
        page.get_by_role("button", name="BLOCK · Stale pending policy").click()
        expect(page.get_by_text("13 stored synthetic traces", exact=False)).to_be_visible()
        page.get_by_role("button", name="HOLD · Unresolved intent").click()
        expect(page.get_by_text("This particular record is historical", exact=False)).to_be_visible()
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

        page.get_by_role("button", name="Policy Studio", exact=True).click()
        page.get_by_role("button", name="Reset synthetic example").click()
        expect(page.get_by_text("Revision 1", exact=False).first).to_be_visible()

        page.get_by_role("button", name="Contract Review", exact=True).click()
        page.get_by_role("button", name="Approve this synthetic revision").click()
        page.get_by_role("button", name="Verification", exact=True).click()
        page.route("**/api/hosted/runs", lambda route: route.fulfill(
            status=401, content_type="application/json",
            body='{"detail":"Judge session ended; open a new workspace."}'), times=1)
        page.get_by_role("button", name="Run fresh verification").click()
        expect(page.get_by_text("Your temporary judge session ended", exact=False)).to_be_visible()
        expect(page.get_by_role("heading", name="Overview")).not_to_be_visible()
        page.context.clear_cookies()
        page.get_by_role("button", name="Start or retry guest session").click()
        expect(page.get_by_role("heading", name="Overview")).to_be_visible()
        expect(page.get_by_text("Unapproved", exact=True)).to_be_visible()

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
