# LogicGuard

> **V12 live competition workspace:** The [hosted judge application](https://logicguard-judge-workspace.onrender.com/) runs bounded, built-in synthetic candidates through the existing assurance engine. [Live HTTPS acceptance](docs/V12_LIVE_ACCEPTANCE.md) passed after PR #7 merged as `ab78ab11cfb5af2f6cc04239e1a923b93f1dd97e`. Guest evidence is unsigned and has no release authority. The [five-minute presenter route](docs/V12_COMPETITION_DEMO_5_MIN.md) uses only supported behavior.

[Open the hosted judge workspace](https://logicguard-judge-workspace.onrender.com/) · [Static GitHub Pages fallback](https://kevinkattakayam.github.io/LogicGuard/) · [V12 submission checklist](submission/V12_COMPETITION_CHECKLIST.md) · [V10.1.0 release](https://github.com/KevinKattakayam/LogicGuard/releases/tag/v10.1.0)

The hosted application provides temporary isolated sessions, policy and intent comparison, exact guest contract revisions, fresh bounded PASS/BLOCK/HOLD, replay, session Trust Graph, unsigned report download and separately labeled retained research. The public HTML, JavaScript and CSS matched the approved V12 build byte for byte; the server does not expose its own commit identifier. The authenticated local release gate and private worker remain separate. GitHub Pages remains an independent fallback.

Follow the local setup below to run the authenticated verifier. The hosted mode executes only three built-in author-controlled synthetic candidates. It cannot upload or execute arbitrary code, target an external system, sign evidence or issue an authoritative release verdict.

| Capability | [Hosted guest workspace](https://logicguard-judge-workspace.onrender.com/) | [Static fallback](https://kevinkattakayam.github.io/LogicGuard/) | Authenticated local workspace |
| --- | --- | --- | --- |
| Policy comparison | Live bounded reference calculations and temporary revisions | Fixed synthetic threshold comparison | Supported simulations and revision review |
| PASS, BLOCK, HOLD | Fresh scoped runs of built-in synthetic candidates; retained results separately labeled | Labeled retained V10 summary | Fresh scoped synthetic verification |
| Trust Graph and evidence | Session-derived graph, replay and unsigned JSON; retained research separately labeled | Unavailable | Local records, inspection and optional signed evidence |
| Approval, candidate execution, signing | Guest synthetic approval and built-in execution; no signing or release authority | Unavailable | Authenticated controlled operations and optional signing |
| Persistence | Temporary memory session; resets on cold start | Browser only | Owner-controlled SQLite |

The full authenticated FastAPI verification workspace remains on owner-controlled loopback: its worker is a host-user subprocess, and the single-operator authentication and SQLite design have not been validated for public multi-user verification. The public guest image uses a bounded, in-memory synthetic execution path with no private worker or signer. See the [V12 architecture and limits](docs/V12_HOSTED_PARITY_CANDIDATE.md), [live acceptance](docs/V12_LIVE_ACCEPTANCE.md) and [local delivery guide](docs/V10_1_DELIVERY.md).

## V10.1 competition release

The local workspace keeps the existing assurance and evidence flow. The separate static judge demonstration provides one bounded approval-limit comparison and labeled retained V10 outcomes. See the [delivery guide](docs/V10_1_DELIVERY.md) for setup, deployment, the public/private capability matrix, acceptance and the presenter sequence. The V10 results below describe the accepted predecessor.

LogicGuard is a local workspace for reviewing a refund-policy change and checking how an application behaves while the policy switches. A reviewer approves a typed business contract; LogicGuard then executes bounded transition traces against an independent reference model and a separate SQLite candidate. The resulting scoped decision is **PASS**, **HOLD**, or **BLOCK**, with replayable evidence. It verifies supported business effects rather than scanning source code for generic vulnerabilities.

**In 30 seconds:** a team lowers a refund approval limit while some refunds are already pending. LogicGuard helps the reviewer choose the governing rule, approve its exact contract revision, exercise the transition against an allowlisted synthetic candidate, and inspect the resulting state, ledger, replay and signed evidence. Advisory policy simulations, clarification planning, trust links and research cannot issue a release decision. The current prototype targets local engineering, QA and policy review; no production customer or independent business-semantic approval is claimed.

```mermaid
flowchart LR
    Reviewer[Authenticated reviewer] --> Intent[Intent and policy review]
    Intent --> Contract[Approved typed revision]
    Contract --> Run[Bounded reference and synthetic candidate run]
    Run --> Gate[Existing scoped PASS / HOLD / BLOCK gate]
    Gate --> Evidence[Retained bundle and optional signed envelope]
    Evidence --> Review[Advisory trust links, inspector and unsigned dossier]
    Research[Read-only Research Lab] --> Review
```

**Stack:** Python/FastAPI orchestration, typed contracts and deterministic reference semantics; SQLite persistence and synthetic candidate; React/TypeScript frontend; pytest, Vitest and Chromium Playwright validation. The local worker is a host-user subprocess, **not** a security sandbox. [Architecture and trust boundaries](docs/ARCHITECTURE.md) · [final V10 validation](docs/V10_RELEASE_STATUS.md) · [V12 five-minute demonstration](docs/V12_COMPETITION_DEMO_5_MIN.md).

For a judge's comparison of strengths, limits and likely questions, see the [V10 jury brief](submission/V10_JURY_BRIEF.md). The [AI and open-source disclosure](submission/AI_AND_OPEN_SOURCE_DISCLOSURE.md) describes tool use and dependency attribution; LogicGuard’s original project code is licensed under [Apache 2.0](LICENSE).

The V3 review path links the validated old and new policy fields to supported refund obligations, then shows each retained required subcase and its evidence status beside the existing gate decision. An offline evidence-gap summary explains missing approval or observations. A downloadable **unsigned** review JSON is useful in pull-request discussion; signed assurance evidence remains a separate artifact. See [V3 review workspace](docs/V3_REVIEW_WORKSPACE.md).

The V4 [Business Change Decision Studio](docs/V4_DECISION_STUDIO.md) adds bounded, reference-only policy comparison for synthetic refund amounts; a history of actual contract revisions; exact obligation-to-observation traceability; and a guided path through the existing release workflow. The Release Readiness Passport remains an unsigned review of the existing gate decision. Simulation, retained research and report presentation cannot approve a contract or authorize a release.

V5 adds a [decision boundary explorer and version-specific evidence review](docs/V5_EVIDENCE_REVIEW.md). It runs the existing reference evaluator immediately below, at and above each supported threshold, then distinguishes current approved-revision evidence from prior or incomplete records. The Passport can compare two stored runs and order advisory review tasks. These views do not execute a candidate or change the gate verdict.

V6 adds a [bounded subscription policy comparison](docs/V6_SUBSCRIPTION_EXPERIMENT.md) in Research Lab. It reuses typed validation, authenticated read-only API access and responsive evidence presentation for seven fixed membership histories. It is **reference-only and experimental**: there is no subscription candidate, approved contract or release verdict. The refund workflow remains the only authoritative domain; [independent semantic review](docs/INDEPENDENT_SEMANTICS_REVIEW_PACKET.md) remains pending for both synthetic domains.

V7 adds an **experimental clarification view** beside the existing refund simulator and subscription Research Lab case. It compares finite reference outcomes under supported interpretations and finds a minimum question set only within the declared catalogue and budget. The [author-controlled MCAP study](docs/MCAP_EXPERIMENT.md) retains its original protocol, a post-result budget amendment and all raw results. Its amended result found a benefit over an irrelevant-first question order but tied fixed relevant and greedy ordering on this tiny pool. It does not approve a contract, establish general question savings or change the release gate. The [accepted V7 guarded run](docs/V8_BASELINE.md) passed 249 backend and 30 frontend tests, build, both Chromium journeys and twelve responsive checks.

V8 adds an [advisory policy review](docs/V8_ADVISORY_REVIEW.md): compare two supported interpretations while changing one declared assumption, record revision-bound feedback under the authenticated local principal, and export an unsigned dossier for a retained run. Feedback is not contract approval or proof of independent human signoff. The existing signed evidence and refund release gate are unchanged. A separate frozen eight-case abstract MCAP study found one question saving against an irrelevant-first order and ties with fixed relevant and greedy schedules on all complete cases; it does not establish general superiority. The [accepted V8 guarded run](docs/V8_ACCEPTANCE.md) passed 255 backend tests, 32 frontend tests, build, both Chromium journeys and twelve responsive checks.

A concrete case: the approval limit falls from ₹10,000 to ₹5,000. A refund created before activation may be approved under the old or active policy, depending on the reviewed clause. A prior approval may survive, yet a new payout must still obey the active account cap. LogicGuard constructs the activation boundary, checks the resulting records and ledger, and blocks a replay-confirmed violation.

For teams changing financial workflows, fixed-policy regression checks each snapshot but can miss the transition between them; schema tests check response shape without deciding the governing business rule. A standalone semantic property can expose a shared reference/candidate mistake, but it cannot choose an ambiguous policy interpretation for a reviewer. LogicGuard links reviewed intent, transition witnesses, independent observations, replay and a bounded release decision. Its four-world and oracle-audit studies provide additional unsigned research evidence, not release authority.

## Four technical contributions

1. **Contract-Directed Transition-Distinguishing Witness Synthesis (CTDWS)** constructs bounded traces around policy activation and checks lifecycle, ledger and policy-provenance effects against an independent reference model.
2. **Executable Intent Disambiguation** turns supported requirement ambiguities into typed hypotheses and reference-derived experiments. An authenticated local reviewer chooses the interpretation and approves the exact revision.
3. **Adaptive Counterfactual Diagnosis** uses confirmed replay, witness reduction and bounded alternative worlds to report supported associations for a semantic discrepancy.
4. **Interaction-Directed Temporal Witness Synthesis** extends CTDWS with required compound probes for preserved approvals and active caps, cross-account capacity and payment-time rechecking.

The contribution is the proposed mechanisms and their integration in a scoped release workflow. The implementation also provides one authoritative [PASS/HOLD/BLOCK gate](docs/RELEASE_ASSURANCE_GATE.md), version 3 Ed25519 evidence, a trusted semantic reader, an authenticated dashboard and local CI. These mechanisms build on established verification, testing and cryptographic techniques; no claim is made that every underlying technique is new.

The optional external model can suggest intent hypotheses; it cannot approve contracts or set release verdicts. A separate, owner-authorized [Phase 11B live study](docs/PHASE11B_LIVE_EVALUATION.md) used one model on fourteen synthetic cases. It was exploratory, produced a false semantic admission, and has no V1 release authority.

Later bounded research includes [concurrent histories](docs/PHASE10D_COMPARATIVE_EVALUATION.md), [source alignment](docs/PHASE11C_ALIGNMENT_RESEARCH.md), an [independent application adapter](docs/PHASE12_RESEARCH_REPORT.md), [corrective validation](docs/PHASE13_RESEARCH_RESULTS.md), and [multi-version policy rollback](docs/PHASE14_RESEARCH_RESULTS.md). The Phase 15 Research Lab presents reviewed summaries; these experiments do not change the V1 signed scopes.

The working [oracle-audited relational contract-delta direction](docs/OARCDA_RESEARCH_CONSOLIDATION.md) consolidates existing four-world, independent-property and response-semantic research without adding release authority. The Research Lab displays four retained synthetic world/property comparisons. A read-only [authentic Oscar case study](docs/V2E1_R1_PUBLICATION_SUMMARY.md) records one direct API-level allocation violation candidate on pre-#4260 source, repeated twice. It is **not** a LogicGuard detection result; #4315 historical migration remains pending. The [five-minute presenter guide](docs/COMPETITION_DEMO_5_MIN.md) separates these research results from the approved refund release workflow.

The [matched synthetic comparison](docs/OARCDA_MATCHED_COMPARISON.md) separates history selection from semantic-oracle effectiveness on author-created refund and inventory cases. At history budget three, fixed relevant plans recognized 8/8 authored target-fault runs with 144 candidate operations; delta-directed recognized 6/8 with 164. On 40 identical histories, reference comparison found 12/16 target-fault rows with eight false positives, while the oracle-audited ablation found 16/16 with zero false positives **and twelve unresolved target-correct rows**. These are bounded synthetic outcomes, not production detection rates. The frozen protocol, first result, correction amendment, corrected raw results and limitations are retained separately.

The retained [V8 acceptance record](docs/V8_ACCEPTANCE.md) documents an earlier 255-backend/32-frontend-test candidate and both Chromium journeys. Its results and earlier failed attempts remain preserved; the [final V10 record](docs/V10_RELEASE_STATUS.md) is the current local validation source. These checks establish supported synthetic behavior, not production accuracy or independent semantic assurance. See the [developer adoption guide](docs/DEVELOPER_ADOPTION.md) and [pending independent semantics packet](docs/INDEPENDENT_SEMANTICS_REVIEW_PACKET.md).

A narrow [V9 advisory association](docs/V9_INTENT_CONTRACT_ASSOCIATION.md) lets an authenticated operator explicitly connect matching clarification feedback to an approved refund clause, with exact revision and approval identities. It does not change the gate. V10 adds an [advisory Assurance Trust Graph and evidence inspector](docs/V10_RELEASE_STATUS.md) over actual revision, feedback, approval, run, signed-envelope and evidence identities. The final authorized host run passed **261 backend and 39 frontend tests**, strict TypeScript, production build, both Chromium journeys and **21 responsive measurements** without document overflow. Graph, inspector, dossier and research views remain advisory; only the existing scoped refund gate issues PASS, HOLD or BLOCK.

## Application

![Enhanced PASS for the approved synthetic refund transition](docs/screenshots/phase8c-pass-viewport.png)

![Compound witness: reference cap denial and candidate payout after activation](docs/screenshots/phase8c-compound-observations.png)

[Populated overview](docs/screenshots/phase8c-overview-populated.png) · [intent experiments](docs/screenshots/phase8c-experiments.png) · [reviewed approval](docs/screenshots/phase8c-approval.png) · [tablet layout](docs/screenshots/phase8b-enhanced-tablet.png) · [signed evidence](docs/screenshots/phase8b-enhanced-evidence.png) · [incomplete-evidence HOLD](docs/screenshots/phase8c-hold-viewport.png) · [cancellation](docs/screenshots/phase8b-cancelled.png)

## Quick start on Linux

Use Python 3.12+, Node 22.12+ and npm. From the repository root:

```bash
python3.12 -m venv /tmp/logicguard-judge-venv
/tmp/logicguard-judge-venv/bin/python -m pip install --upgrade pip
/tmp/logicguard-judge-venv/bin/python -m pip install -e '.[test]'
cd frontend
npm ci --no-bin-links
npm run build
cd ..
/tmp/logicguard-judge-venv/bin/python -m scripts.bootstrap_token /tmp/logicguard-token
/tmp/logicguard-judge-venv/bin/python -m scripts.security_keys --private /tmp/logicguard-signing.pem --public /tmp/logicguard-trusted.pem
export LOGICGUARD_BOOTSTRAP_TOKEN_FILE=/tmp/logicguard-token
export LOGICGUARD_SIGNING_KEY=/tmp/logicguard-signing.pem
export LOGICGUARD_TRUSTED_PUBKEY=/tmp/logicguard-trusted.pem
/tmp/logicguard-judge-venv/bin/python -m scripts.run_web --demo --db /tmp/logicguard-demo.db
```

Open <http://127.0.0.1:8000>, enter the token from `/tmp/logicguard-token`, and use the offline analysis option. Stop with Ctrl-C. `--demo` exposes only controlled synthetic fault variants. Keep token and private key files outside the repository. On a shared filesystem that rejects virtual-environment symlinks, keep the venv under `/tmp` as above; `--no-bin-links` avoids npm symlink creation. The [judge guide](docs/JUDGE_GUIDE.md) walks through the UI and CLI.

## Scoped verification and CI

`BASE_TRANSITION_V1` preserves the historical base obligations. `ENHANCED_INTERACTION_V2` additionally requires applicable compound-state evidence. The operator explicitly selects the scope. A base PASS does not meet an enhanced requirement. PASS is bounded assurance; BLOCK requires a replay-confirmed semantic violation; HOLD identifies required evidence that remains insufficient.

```bash
/tmp/logicguard-judge-venv/bin/python -m scripts.ci_assurance --contract examples/approved_contract.json --scope ENHANCED_INTERACTION_V2 --output-dir /tmp/lg-correct
/tmp/logicguard-judge-venv/bin/python -m scripts.ci_assurance --contract examples/approved_contract.json --scope ENHANCED_INTERACTION_V2 --candidate stale_pending --demo-fault --output-dir /tmp/lg-transition
/tmp/logicguard-judge-venv/bin/python -m scripts.ci_assurance --contract examples/approved_contract.json --scope ENHANCED_INTERACTION_V2 --candidate approval_bypasses_cap --demo-fault --output-dir /tmp/lg-compound
/tmp/logicguard-judge-venv/bin/python -m scripts.ci_assurance --contract examples/approved_contract.json --scope ENHANCED_INTERACTION_V2 --interaction-trace-budget 0 --output-dir /tmp/lg-hold
```

Expected exits are **0, 3, 3, 2** respectively. The contract-file examples are unsigned semantic CI checks. Trusted signed release evidence additionally requires authenticated local approval, a private signing key and an independently configured trusted public key. Exit 4 means input/infrastructure error; exit 5 means a required trusted signature was unavailable.

## Evidence and limits

The [final results](docs/FINAL_RESULTS.md) keep transition and interaction fault populations separate. Phase 3 larger-budget CTDWS and all-cut each detected 54/54 applicable repeated cases, with 4,668 versus 14,892 initial operations. Phase 7 larger-budget interaction-directed and all-cut each detected 18/18, with 3,480 versus 15,696 initial operations. These author-created synthetic experiments exclude replay and diagnosis from those operation comparisons. Neither greedy scheduler showed an execution-count advantage. See the raw artifacts and the [oracle review worksheet](docs/ORACLE_REVIEW_WORKSHEET.md); independent semantic review is pending.

The protected V1 local suite, clean-install procedure, Chromium journey, dependency audits and remaining gaps are recorded in [release readiness](RELEASE_READINESS.md). [Phase 16 readiness](docs/PHASE16_RELEASE_READINESS.md) records the owner-validated integrated candidate, including a clean host install, full Chromium journey, 173 backend tests and bounded local-socket adapter check. The experimental adapter remains unsigned and separate from release authority. Docker daemon access was unavailable, so restricted-container execution is not claimed. The normal subprocess shares the host user. At Phase 16, remote CI and deployment were still pending. Independent external semantic approval remains pending, and historical Round 1 artifacts were unavailable.

## Testing and documentation

[GitHub Actions on the V10.1.0 merge](https://github.com/KevinKattakayam/LogicGuard/actions/runs/49851031954) passed 261 backend tests and 39 frontend tests, strict TypeScript, and both builds. Browser acceptance was run separately on the owner’s Ubuntu laptop, including both authenticated journeys and the judge demonstration.

[V11 post-merge CI](https://github.com/KevinKattakayam/LogicGuard/actions/runs/49889135480) passed on the exact merged tree. The reviewed PR's [Chromium run](https://github.com/KevinKattakayam/LogicGuard/actions/runs/49887270597) passed 265 backend and 39 frontend tests, strict TypeScript, three builds, hosted artifact and Docker checks, then captured 18 screenshots across six hosted screens at 1440, 900 and 390 px with no document overflow or page errors. The CI runner passed the unchanged resource gate first. At PR review, the owner laptop's gate denied local heavyweight validation below 4 GiB available memory, so **local browser acceptance had not run before merge**. Those CI checks alone did not verify the later Render deployment. See [testing evidence](submission/TESTING_AND_BENCHMARK_EVIDENCE.md), the [V11 presenter route](docs/V11_JUDGE_EXPERIENCE.md) and the [competition checklist](submission/V11_COMPETITION_CHECKLIST.md).

After the owner-triggered Render deployment, the public HTTPS root, health/readiness, hashed assets and bounded guest API were checked. A separate **live** Chromium run exercised all six screens at 1440, 900 and 390 px and saved 18 screenshots with no document overflow or page errors; contract history was additionally awaited and inspected at desktop and mobile sizes. This live run occurred later, when the unchanged laptop resource gate passed. The site remains a synthetic guest demonstration, not a production verification service. [Live acceptance details](submission/TESTING_AND_BENCHMARK_EVIDENCE.md#live-render-acceptance).

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/python -m scripts.research_resource_admission
.venv/bin/python -m pytest -q
cd frontend && npm ci && npm test -- --run && npm run typecheck && npm run build && npm run build:judge && npm run build:hosted
```

[Architecture](docs/ARCHITECTURE.md) · [Contract semantics](docs/CONTRACT_SEMANTICS.md) · [Intent and approval](docs/AI_INTENT_ANALYSIS.md) · [CTDWS](docs/CTDWS_ALGORITHM.md) · [Interaction extension](docs/INTERACTION_DIRECTED_VERIFICATION.md) · [Evidence signing](docs/EVIDENCE_SIGNING.md) · [Developer adoption](docs/DEVELOPER_ADOPTION.md) · [Independent review packet](docs/INDEPENDENT_SEMANTICS_REVIEW_PACKET.md) · [Security review](docs/FINAL_SECURITY_REVIEW.md) · [Judge guide](docs/JUDGE_GUIDE.md) · [optional live-provider setup](docs/AI_LIVE_VALIDATION_SETUP.md) · [GitHub Pages and release procedure](docs/V10_1_GITHUB_PAGES.md)

ChatGPT assisted planning and technical refinement; Codex CLI assisted implementation, testing and documentation. Runtime verification remains deterministic and human approval controls contract authority. Major open-source dependencies and verified license metadata are listed in [the disclosure](submission/AI_AND_OPEN_SOURCE_DISCLOSURE.md). See the [project license](LICENSE) and [third-party notices](THIRD_PARTY_NOTICES.md) for their respective terms.
