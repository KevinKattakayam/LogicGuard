# V11 judge experience

The V11 source improves the **public guest reference workspace** while preserving the authenticated local verifier, published V10.1.0 release and [GitHub Pages fallback](https://kevinkattakayam.github.io/LogicGuard/). PR #4 merged the reviewed tree as `55f0305a8450c87c252cf66c4ebb6f5b9f6d5655`. The owner reports redeploying documentation-complete main commit `57d72637c81a589b3279e4198c0fdad08cb88c5b` to the existing [Render service](https://logicguard-judge-workspace.onrender.com/). Independent HTTPS, bounded functional and live Chromium checks confirmed the V11 behavior there; the public site does not expose an independent commit identity.

## Judge path and business value

The Overview gives an ordered five-step walkthrough. Its example refund amount is selected between the current synthetic limits, then evaluated by the **existing FastAPI reference simulator**. The two displayed decisions are live calculations, clearly labeled as reference expectations. The business question is whether a refund that crosses activation follows the active policy or its creation policy. This demonstrates a decision risk and review task; it does not estimate money saved, customer impact or production effectiveness.

Policy Studio, Intent Review and Contract Review remain the same V10.1 components. The Evidence Review adds a selector for the previously retained PASS, BLOCK and HOLD summaries. Only the BLOCK bundle has the stated trace and replay counts; the other summaries do not acquire invented measurements. The Trust Graph remains a sanitized projection. Signed evidence and private originals remain local.

Research Lab adds a four-world view from **four selected author-created retained refund cases**. Its ₹10,000→₹5,000 research fixture is separate from the current guest draft. The checked-in `backend/app/hosted/four_world_public.json` is a minimized projection of the existing corrected exploratory artifact `benchmarks/raw/v2c_corrected_exploratory.json`, SHA-256 `57d03e93d3eda5d047ca66e345c60bf05ee325b2c27fa1755532ad689366ce02`. The public projection contains only typed operation kinds and amounts, final decision and refund states, ledger counts, property statuses and recorded classifications. It omits account, operation and refund identities, raw ledger entries and private runtime data. A test compares its source digest and each projected world against the retained source. Selecting a case changes **which stored result is displayed**; it never runs the experiment or a candidate.

The four worlds show previous reference and target beside updated reference and target. The shared-violation case demonstrates that reference/target agreement alone can miss an author-defined property violation. The reference-output case shows disagreement. These are bounded same-author synthetic findings. The property is separately coded but its business meaning was not independently approved. This integration improves diagnosis visibility; no general research novelty or real-world detection rate is claimed.

```mermaid
flowchart LR
    Browser[Guest browser session] --> UI[V10.1 React interface]
    UI --> API[Bounded hosted FastAPI reference API]
    API --> Model[Existing synthetic reference model]
    API --> Retained[Sanitized retained summaries]
    API --> Four[Minimized four-world projection]
    Local[Authenticated local verifier] --> Gate[Scoped release gate and signed evidence]
```

The public image excludes the local worker, verifier entry points, signer, private keys, mutable database and arbitrary target execution. Only the local gate can issue authoritative decisions under `BASE_TRANSITION_V1` or `ENHANCED_INTERACTION_V2`.

## Five-minute presenter sequence

1. **0:00–0:40 · Overview.** Say: “A refund approval limit changes while requests are already pending. LogicGuard makes the business decision explicit before anyone claims a release is ready.” Show the live previous/proposed reference outcomes and the guest-mode notice.
2. **0:40–1:45 · Policy Studio.** Save a bounded synthetic draft, compare a refund between the limits, and explore threshold boundaries. Say: “These are reference expectations, not candidate observations.”
3. **1:45–2:35 · Intent and Contract Review.** Compare the active-versus-creation policy interpretations; show the temporary revision. Say: “The question is which rule governs pending refunds. This guest draft has no reviewer approval.”
4. **2:35–3:45 · Evidence Review.** Select retained BLOCK, then HOLD and PASS. Inspect a Trust Graph record. Say: “These labels came from previous controlled local synthetic runs. The hosted site neither reruns the candidate nor signs evidence.”
5. **3:45–5:00 · Research Lab and boundary.** Switch between the expected-change, shared-violation and reference-output four-world cases. Say: “Four stored worlds reveal where reference and target agree, disagree, or share a property violation. This author-created research is advisory; the private local gate remains the only release authority.” End on the static Pages fallback or local setup link if time allows.

Use a clean 1440×900 recording at 100% browser zoom, hide browser profiles, notifications and unrelated tabs, and never show tokens, keys, local paths or private evidence. Label all retained results on screen and in narration. Do not present a saved guest draft or four-world case selection as a new verification run.

## Validation and release gates

The reviewed PR passed [push CI](https://github.com/KevinKattakayam/LogicGuard/actions/runs/49887252964) and [PR CI](https://github.com/KevinKattakayam/LogicGuard/actions/runs/49887270597); [post-merge CI](https://github.com/KevinKattakayam/LogicGuard/actions/runs/49889135480) passed on the exact approved tree. The unchanged resource admission gate passed on the GitHub runner before installation and validation. The suite recorded 265 backend and 39 frontend passes, strict TypeScript, local/static/hosted production builds, hosted artifact allowlist, Docker build and bounded assurance CI. Real Chromium exercised all six guest screens at 1440, 900 and 390 px: 18 screenshots, no document overflow offenders, no page errors, and sampled privileged routes unavailable. The hosted container peaked at 41,578,496 bytes under 512 MiB and 0.1 CPU limits in CI. Backend tests check session isolation, bounded inputs and the four-world source binding. Durable logs, checksums and screenshots are retained in the owner's `logicguard-v11-validation` directory outside the repository.

At PR review, the owner laptop's resource gate denied local heavyweight validation below 4 GiB available memory. **Local V11 browser acceptance was not executed before merge**; CI Chromium acceptance was the release gate. After Render deployment, the unchanged laptop gate passed and the same Chromium journey ran against the public HTTPS service. It saved 18 live screenshots across six screens and three widths, with zero document overflow offenders or page errors and sampled privileged routes unavailable. A separate awaited check confirmed that Contract Review history finished rendering on desktop and mobile; the initial journey's contract screenshots had caught the loading state. The CI memory measurement is not a Render performance guarantee. The existing GitHub Pages site remains available throughout.
