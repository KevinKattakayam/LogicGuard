# Local demonstration

1. Start the built workspace with `python -m scripts.run_web --demo` and open `http://127.0.0.1:8000`.
2. In Change Requests, choose Correct transition, Stale pending approval, Duplicate payment across activation, Stale aggregate cap, or Unresolved pending intent. These presets supply inputs; all outcomes are computed by the real engine. Edit policy amounts to test new values.
3. Create the request. In Intent Review run Offline analysis, generate experiments, inspect the old-policy / activation / new-policy timeline, and select supported pending and approved semantics.
4. In Contracts, inspect invariants and approve through the authenticated local operator session. This establishes possession of the configured local token, not an externally verified human identity.
5. In Verification Runs, select the server-controlled candidate and start a bounded run. Polling shows actual stage. Inspect PASS, HOLD or BLOCK and required subcases.
6. For BLOCK, open Findings & Diagnosis. Inspect original and reduced witnesses, expected and observed state/ledger/provenance, and run fresh replay or diagnosis.
7. Download the JSON evidence in Evidence & Reports. Import only for inspection; imported PASS is never release authority.
8. Edit the request as a new revision. The old approval remains in history and the new revision requires review. Start a run on unresolved intent to observe HOLD.

The default reduction uses a ₹10,000 old and ₹5,000 new approval limit. The experiment amount is synthesized by the reference engine, not fixed by the UI. Only synthetic refund and payout records are used.

For the V5 path, use a different supported new limit such as ₹4,300 and choose **Explore threshold boundaries** in Intent Review. The table shows reference expectations only. After recording two real runs, inspect **Version-specific evidence review** in Evidence & Reports, select the other run and compare retained gate results. A prior-revision run remains prior evidence, and the advisory review plan never changes a gate decision. The full timed route is in [the five-minute guide](COMPETITION_DEMO_5_MIN.md).

## Phase 6 authenticated path

Generate a token and Ed25519 pair using the README commands, configure their paths, start with `--demo`, and sign in. The browser script `scripts/e2e_web.py` then exercises login, an unfamiliar policy configuration, reference intent experiments, authenticated approval, PASS, BLOCK, signed evidence download, trusted signature inspection, altered-envelope rejection, stale-revision HOLD, reload persistence and logout denial. It requires the configured token file environment variable and a running signed server. Screenshots are genuine browser captures, not generated mockups. Worker cancellation is tested through the API; a fast browser run may finish before a cancel button can be clicked.
# Phase 7 compound demonstration

Start the local server with `--demo`; for a repeatable browser cancellation
check add `--demo-worker-delay 1.5` (this option is rejected without `--demo`).
After approving a policy change, open **Interaction Lab**, choose the
controlled **Preserved approval bypasses cap** candidate and run the bounded
probes. The reference-denied payment and candidate-paid ledger appear beside
the generated trace. This experimental BLOCK is separate from the normal
signed release verdict. The real browser journey in `scripts/e2e_web.py`
also exercises signed evidence, stale-intent HOLD, cancellation and logout.
