# Competition architecture and trust boundaries

LogicGuard's supported release product checks **one typed synthetic refund-policy domain**. The bounded subscription comparison and Research Lab are reference-only or retained research. The target users are engineering, QA, policy-owner and release-review teams that need to agree on what a policy change means and inspect what a bounded test actually established. This is an engineering prototype, not a production multi-tenant assurance service.

## System context

```mermaid
flowchart LR
  Owner[Policy owner or local reviewer] --> Browser[React workspace]
  Dev[Developer or QA] --> Browser
  Browser --> API[Loopback FastAPI boundary]
  API --> DB[(SQLite revisions, feedback, approvals, runs, audit)]
  API --> Intent[Offline intent and bounded reference analysis]
  API --> Engine[Bounded refund verification orchestration]
  Engine --> Ref[Independent refund reference model]
  Engine --> Worker[Allowlisted host-user candidate subprocess]
  Ref --> Gate[Existing scoped release gate]
  Worker --> Gate
  Gate --> Evidence[Retained observations and replay]
  Evidence --> Sign[Parent-process Ed25519 signer]
  DB --> Dossier[Unsigned advisory dossier]
  Evidence --> Dossier
  API --> Lab[Read-only retained Research Lab]
```

The browser may request supported operations but cannot send a release verdict, reviewer identity, arbitrary executable, provider endpoint or signing payload. The parent API enforces local authentication, CSRF, origin and request-size checks. The worker shares the host user and is **not a security sandbox**. The signing key stays outside the checkout and worker environment. A public key embedded in downloaded evidence is not a trust root.

## Decision and evidence sequence

```mermaid
sequenceDiagram
  actor Reviewer
  participant UI as React workspace
  participant API as FastAPI and session
  participant DB as SQLite
  participant Ref as Reference evaluator
  participant Worker as Candidate worker
  participant Gate as Scoped gate
  Reviewer->>UI: Propose supported refund change
  UI->>API: Create exact revision
  API->>DB: Persist requirement and policy snapshots
  UI->>API: Request MCAP catalogue and counterfactual
  API->>Ref: Evaluate fixed histories under supported interpretations
  Ref-->>UI: Advisory expected outcomes and finite question set
  Reviewer->>UI: Record local advisory feedback
  UI->>API: POST revision, catalogue, question, response and rationale
  API->>DB: Atomically bind to latest revision and session principal
  Note over Reviewer,DB: Feedback has no automatic link to the approved contract
  Reviewer->>UI: Select grounded hypotheses and approve exact revision
  API->>DB: Persist authenticated approval and contract identity
  UI->>API: Start allowlisted bounded verification
  API->>Worker: Run isolated fixture as host-user subprocess
  API->>Ref: Evaluate same typed operation history
  Worker-->>Gate: Candidate observations
  Ref-->>Gate: Expected observations
  Gate-->>DB: PASS, HOLD or replay-confirmed BLOCK with coverage
  API-->>UI: Retained decision and evidence
  API-->>UI: Unsigned dossier copying the decision
  API-->>UI: Separate signed assurance evidence if configured
```

The MCAP catalogue identifies *which supported outcomes depend on interpretation*. Its exact subset search is conventional finite partition coverage under a declared budget. The offline analyzer and reference evaluator propose executable examples. The existing approval endpoint, not MCAP feedback, makes an exact revision authoritative. CTDWS then plans activation-boundary traces; the base and enhanced scopes have distinct required evidence. A confirmed replayed violation yields BLOCK; missing mandatory evidence yields HOLD; PASS covers only the approved contract, measured candidate identity, declared scope and budgets.

## Implemented patterns and limits

| Actual source boundary | Pattern and reason | Limit |
| --- | --- | --- |
| Typed contracts and `ReferenceModel` versus SQLite candidate | Separate reference and target implementations make observable disagreement testable | Shared author interpretation can still be wrong |
| Allowlisted candidate adapters and scoped planners | Ports/adapters and strategy choices keep the synthetic target and trace selection replaceable within supported bounds | No arbitrary application adapter or runtime sandbox |
| Obligation and required-subcase specifications | Explicit coverage accounting makes missing evidence visible to the gate | Bounded search cannot prove universal absence of defects |
| `Store` append-only revisions and semantic reviews | Revision-specific identity and transaction checks prevent silent feedback transfer | SQLite administrator can alter local history; audit is not externally anchored |
| Signed evidence envelope and trusted verifier | Domain-separated Ed25519 signature binds supported evidence to a configured key | Signature authenticates bytes and origin relative to that key, not honest execution |
| Unsigned review and dossier projections | Read models compose retained records without a second gate | No automatic link from MCAP feedback to the approved contract |
| Research Lab projections | Read-only boundary prevents authored synthetic or Oscar results from influencing release authority | Author-controlled results do not establish production accuracy |

The authoritative release scopes remain **`BASE_TRANSITION_V1`** and **`ENHANCED_INTERACTION_V2`**, both for the supported refund workflow. The optional external intent provider is server controlled and can propose review material only; the normal demonstration uses offline analysis. A separate authorized live-model study exists, but it does not make the V8 flow a validated live AI product. The hosted Docker image and GitHub Actions CI were validated for the bounded guest workspace; the local host-user verification worker is still **not** isolated by Docker or safe for public execution. See [architecture detail](ARCHITECTURE.md), [signed evidence semantics](EVIDENCE_SIGNING.md), [V11 guest design](V11_JUDGE_EXPERIENCE.md) and [limitations](KNOWN_LIMITATIONS.md).

## Public guest branch

```mermaid
flowchart LR
  Guest[Public judge browser] --> HostedUI[V10.1 React interface with V11 judge guide]
  HostedUI --> HostedAPI[Bounded FastAPI guest routes]
  HostedAPI --> Session[Temporary isolated memory session]
  HostedAPI --> Reference[Existing synthetic reference calculations]
  HostedAPI --> Retained[Sanitized retained evidence and four-world projection]
  Local[Authenticated local application] --> Worker[Allowlisted host-user worker]
  Worker --> Gate[Authoritative scoped gate]
```

The public container copies only hosted API and reference dependencies. Its session state is temporary; it has no mutable verification database, worker, signing key, candidate execution endpoint or release gate. Live hosted calculations are reference expectations. Stored PASS, BLOCK and HOLD summaries and four-world observations retain their historical provenance. After the owner-triggered redeploy, the V11 guest interface and supported workflows were checked at the live Render HTTPS URL; see [live acceptance](../submission/TESTING_AND_BENCHMARK_EVIDENCE.md#live-render-acceptance).

The separate [V12 bounded hosted assurance candidate](V12_HOSTED_PARITY_CANDIDATE.md) proposes fresh built-in synthetic verification through selected modules of the existing planner, candidate adapter and scoped gate. That candidate retains temporary guest data, unsigned evidence and no public release authority. This V11 architecture paragraph continues to describe the currently deployed service until owner-approved merge and redeployment.
