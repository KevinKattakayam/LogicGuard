# Local web application

The Research Lab includes a read-only [Oscar E1-R1 case study](V2E1_R1_PUBLICATION_SUMMARY.md). The frontend receives a fixed server-owned evidence index, renders the expected/observed shared-stock sequence and labels two replay records as **one** candidate finding. It displays current local digest availability; matching hashes do not authenticate execution. This research view cannot start an external workload or affect an approved release verdict. The [five-minute presenter guide](COMPETITION_DEMO_5_MIN.md) keeps the external case separate from the refund release workflow.
It also projects four selected cases from the retained V2-C synthetic artifact into an inspectable four-world table. The table shows the same typed history, each final operation result and refund state, ledger count and separately coded property outcome. Raw final observations expose amounts and provenance. Selection changes the displayed retained case only; it does not run a new experiment or change a release verdict. The author-created property semantics and source artifact digest remain visible.
The Research Lab's [matched synthetic comparison](OARCDA_MATCHED_COMPARISON.md) has a budget selector for the equal-information history-pool study and a separate semantic-oracle ablation table. The latter shows false positives and unresolved rows alongside detections, so abstentions cannot look like accepted controls. Response-rule alternatives, mutation information advantage, correction provenance and content digests are expandable. All values come from retained server-side artifacts; the frontend computes no verdict.
The matched and four-world views passed the first authorized host build and were inspected in real Chromium. That Research Lab journey failed its 390 px overflow assertion; desktop and tablet widths matched. The long case selector was constrained in source, and the browser check now reports offending elements. A fresh [guarded host run](OARCDA_BROWSER_VALIDATION.md) is still required before claiming responsive validation of the correction. The first host run's synthetic release workflow passed independently of that Research Lab failure.

The Phase 15 development workspace adds a read-only Research Lab and reviewed capability inventory. See [PHASE15_PLATFORM.md](PHASE15_PLATFORM.md) for its authority matrix and navigation. The protected V1 release workflow remains the judge demonstration path.

The React workspace reads the LogicGuard orchestration API. It does not calculate policy decisions, reference outcomes, coverage or release verdicts. The FastAPI process owns the SQLite orchestration database and calls the existing `IntentWorkflow`, CTDWS planner and assurance gate. The demonstration refund target remains an independent candidate implementation.

## Screens

- Overview: persisted requests and run outcomes.
- Change Requests: exact minor-unit input, server presets and authoritative policy diff.
- Intent Review (Business Intent Studio): offline or explicitly selected live analysis, source-grounded hypotheses, reference-executed distinguishing experiments and reviewer selection.
- Contracts: selected semantics, contract hash, protected invariants and local approval record.
- Verification Runs (Evidence-Aware Release Gate): queued/running/completed state, backend decision and required subcases.
- Findings & Diagnosis: raw expected/actual observations, original/reduced temporal witnesses, a collapsed per-step evidence timeline where observations exist, fresh replay and controlled comparison worlds. Missing step observations remain visibly missing.
- Evidence & Reports: versioned bundle download, print view and untrusted bundle inspection. The unresolved total includes required interaction gaps.
- Interaction Lab: bounded, unsigned compound probes on an approved revision.
- Benchmarks: reads preserved original-transition and compound-study JSON artifacts through fixed API routes.
- Research Lab: authenticated, read-only capability inventory, a four-world Policy Evolution Explorer and an Oracle Integrity Inspector using reviewed retained research. CLI-only studies have no browser execution control.
- Settings & About: local security and optional provider status, without credentials.

Run states and verdicts are separate. Progress reports real stages and completed counts; no synthetic percentage is generated. A server restart records queued/running jobs as interrupted. Completed run bundles remain available. The worker pool permits at most two concurrent runs. Cancellation requests race with completion through the server's persisted run state; a cancelled run cannot publish a completed verdict or signed bundle.

## Local development

Install Python dependencies as in the README. On filesystems where symlinks fail, use `npm ci --no-bin-links`; npm scripts invoke package entry points through `node`. Run `npm run build` and start `python -m scripts.run_web --demo` to serve the built app at `http://127.0.0.1:8000`. For hot reload, start `npm run dev` and use `http://127.0.0.1:5173` with the backend on port 8000. The API process binds loopback in the supplied script.

The application supports one trusted local operator with token-backed sessions and CSRF protection. Browser-origin and host checks are additional local safeguards, not authenticated remote access. Local reviewer and candidate labels are assertions. The worker runs under the host user; this is not isolation for arbitrary untrusted applications. Do not expose this prototype as a public multi-user service without a separate security review.

## Browser captures

These are Chromium screenshots of the running local application: [Overview](screenshots/overview.png), [intent experiment](screenshots/intent-review.png), [PASS report](screenshots/pass-report.png), [BLOCK finding](screenshots/block-finding.png), and [tablet overview](screenshots/tablet-overview.png). The intent and finding captures use a ₹4,300 new approval limit generated by editing the form; the business observations came from the backend.

## Phase 6 security controls in the UI

The frontend now presents token login and logout and displays the authenticated local principal. It sends the session CSRF token on mutations. Approval no longer has a reviewer-name input; the server records the session principal. Verification shows a cancel action while a worker is queued or running. Evidence views distinguish unsigned bundles from signed attestations, display the measured candidate manifest, download signed JSON and inspect signatures against the server-configured trust key. The Settings view reports local-process execution and actual audit rows. No frontend counter or signature badge determines a release verdict.

The prototype still assumes one local operator. Browser login does not provide third-party identity verification. Imported evidence remains inspection-only. See `AUTHENTICATION.md` and `EVIDENCE_SIGNING.md`.
# Phase 7 Interaction Lab

The authenticated Interaction Lab selects an approved change and a
server-controlled experimental candidate. It displays reference-validated
compound traces with a visible policy activation step, expected and observed
final decisions, ledgers, applicability and replay status. The screen labels
the result experimental and separate from the signed release gate. Actual
desktop/tablet captures are in `docs/screenshots/interaction-lab-phase7.png`
and `interaction-lab-tablet-phase7.png`.

## Phase 16 host validation

The authenticated Research Lab view was exercised in real Chromium on desktop and a 390-pixel viewport. An off-screen narrow navigation item remained clickable, and the page had no document-width overflow. The same journey checked correct PASS, two BLOCK variants, budget HOLD, stale approval, cancellation, signed-evidence inspection and tamper rejection, reload persistence and denied mutation after logout. A post-fix fresh browser run confirmed the narrower presentation corrections. See [the Phase 16 evidence report](PHASE16_RELEASE_READINESS.md). The Research Lab remains read-only; its CLI-only modules cannot be started from the browser.
## V3 review screens

Intent Review includes a typed Business Policy Impact section after the authoritative old/new policy diff. It shows supported field-to-obligation links and preserved rule IDs. The existing reference-derived experiment remains an offline comparison of approved-grammar interpretations, not application verification.

Evidence & Reports includes a Unified Release Review for a selected persisted run. It shows the exact historical change revision, the server gate's decision, required subcase evidence states and deterministic evidence gaps. The JSON review download is explicitly unsigned and non-authoritative; signed assurance evidence remains separate. Missing records display `NOT_EVALUATED`. Research Lab remains read-only and outside the release gate. See [V3 review workspace](V3_REVIEW_WORKSPACE.md).

## V5 advisory screens

Intent Review's existing simulator now offers a bounded decision-boundary table. It shows reference-only fresh and pending decisions below, at and above supported approval limits. Evidence & Reports adds a version-specific evidence panel inside the existing Passport: current versus previous revision binding, prioritized review tasks and a comparison to another stored run of the same change. A different approved contract or release scope prevents semantic subcase equivalence. These views cannot grant approval or release. [V5 evidence review](V5_EVIDENCE_REVIEW.md) documents exact data and limits. Fresh V5 Chromium validation remains pending after a loopback bind failure; prior screenshots must not be treated as V5 visual evidence.
