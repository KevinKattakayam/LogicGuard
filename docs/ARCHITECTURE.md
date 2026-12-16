# Architecture

LogicGuard supports one typed synthetic refund-policy domain. The React workspace and FastAPI API manage requirement revisions, offline or optional provider-assisted intent proposals, local approval, bounded verification runs and evidence. The reference model and SQLite demonstration candidate implement decisions separately; shared types contain no normative decision logic. This structural separation does not prove the reference is correct. [The oracle worksheet](ORACLE_REVIEW_WORKSHEET.md) records author reasoning for external review.

## System

```mermaid
flowchart LR
  UI[React and TypeScript workspace] --> AUTH[Loopback FastAPI: session, CSRF, origin and body limits]
  CI[Local CI command] --> GATE[Scoped PASS / HOLD / BLOCK gate]
  AUTH --> STORE[(SQLite revisions, approvals, runs and audit)]
  AUTH --> INTENT[Offline analysis and executable disambiguation]
  INTENT -. optional, opt-in .-> PROVIDER[External hypothesis provider]
  AUTH --> WORKER[Allowlisted host-user subprocess]
  WORKER --> BASE[Original CTDWS transition planner]
  WORKER --> COMPOUND[Interaction-directed planner]
  BASE --> REF[Independent reference model]
  COMPOUND --> REF
  WORKER --> CAND[Separate SQLite refund candidate]
  REF --> COMPARE[Raw semantic comparison]
  CAND --> COMPARE
  COMPARE --> REPLAY[Fresh replay, reduction and diagnosis]
  REPLAY --> GATE
  GATE --> BUNDLE[Versioned evidence bundle]
  BUNDLE --> SIGN[Parent-process Ed25519 signing]
  SIGN --> VERIFY[Trusted semantic and signature verifier]
```

The browser cannot provide authoritative coverage or verdicts. The target cannot approve a contract or sign evidence. The API stores the requested scope and publishes a completed result transactionally. The parent process validates the measured source/configuration manifest before signing. Imported evidence is inspection-only.

## V7 advisory clarification analysis

```mermaid
flowchart LR
  REV[Stored refund revision or fixed subscription policies] --> CAT[Finite typed interpretation catalogue]
  CAT --> REFCASE[Existing deterministic reference evaluators]
  REFCASE --> VECTORS[Complete observable outcome vectors]
  VECTORS --> PAIRS[Outcome-distinct interpretation pairs]
  QUESTIONS[Declared supported question answers] --> EXACT[Bounded exact subset search]
  PAIRS --> EXACT
  EXACT --> UI[Advisory sensitivity and question view]
  UI -. human review still required .-> INTENT[Existing grounded hypothesis selection]
  INTENT --> APPROVAL[Authenticated exact-revision approval]
  APPROVAL --> GATE[Existing refund release scopes only]
```

The [MCAP experiment](MCAP_EXPERIMENT.md) reuses the existing refund and subscription reference models. Its authenticated GET projections do not write reviewer responses or connect to the gate. Missing observations prevent equivalence claims; unanswerable questions and subset-budget exhaustion remain explicit. The exact search is finite set-cover enumeration, not a proof of business-intent correctness. Subscription remains unsigned and reference-only.

## V8 advisory review and dossier

The [V8 review extension](V8_ADVISORY_REVIEW.md) reuses the MCAP refund catalogue to compare two interpretations over identical fixed reference histories. The API accepts only catalogue IDs differing in one declared assumption. A new append-only SQLite `semantic_reviews` table stores feedback under the authenticated local principal, exact change revision and catalogue hash. Session and CSRF middleware protect writes; the insert checks the latest revision in the same transaction. The existing contract selection and approval endpoints remain separate. Feedback cannot approve a contract or affect `BASE_TRANSITION_V1` or `ENHANCED_INTERACTION_V2`.

The unsigned dossier composes the exact run revision, its retained feedback, traceability projection, current revision relationship and existing gate result. It performs identity checks before serialization and has no signing or verdict path. Earlier-revision records remain historical. The signer and target worker do not receive reviewer feedback. The local principal is a bootstrap-token possessor, not an externally verified independent reviewer.

## Verification data flow

```mermaid
flowchart LR
  REQ[Requirement source] --> POLICY[Validated old and new policy snapshots]
  POLICY --> HYP[Typed, source-bound hypotheses]
  HYP --> EXP[Reference-generated distinguishing experiments]
  EXP --> APPROVAL[Authenticated local review and revision-bound approval]
  APPROVAL --> SCOPE[Explicit base or enhanced scope request]
  SCOPE --> TRACE[Base and required compound traces]
  TRACE --> EFFECTS[Reference and candidate business effects]
  EFFECTS --> REPLAY[Fresh replay and bounded diagnosis]
  REPLAY --> DECISION[Authoritative scoped PASS, HOLD or BLOCK]
  DECISION --> EVIDENCE[Versioned bundle and signed envelope]
```

`BASE_TRANSITION_V1` preserves base obligations. `ENHANCED_INTERACTION_V2` includes applicable approval/cap, cross-account capacity and payment-recheck interactions. Missing required construction or execution is HOLD. A replay-confirmed violation in either part is BLOCK even if another obligation remains unresolved. PASS is bounded to the approved contract, candidate identity, adapter and budgets. Historical bundle schemas 1 and 2 remain base evidence; schema 3 carries explicit scope and interaction records.

## Trust boundaries and access

| Component | Session | Signing private key | Provider credential | Synthetic candidate | Requirement sources and bundles |
|---|---|---|---|---|---|
| Browser | Cookie and CSRF token | No | No | Selects allowlisted name only | Displays authenticated local data; downloads evidence |
| FastAPI parent | Validates local session | Yes, if configured | Yes, for opt-in provider | Launches allowlisted worker | Persists revisions, runs and signed evidence |
| Intent provider | No | No | Receives bearer credential from parent | No | Receives bounded synthetic requirement text and policy metadata only on authorized live call |
| Worker subprocess | No | Not passed through environment | Not passed through environment | Executes allowlisted SQLite target | Receives approved revision snapshot and writes temporary result |
| Trusted evidence verifier | No | No | No | No | Reads bundle and independently configured public key |
| Local CI | No browser session | Optional, only for approved DB workflow | No | Allowlisted synthetic target | Writes semantic evidence and optional signed attestation |

The worker environment is reduced to PATH, PYTHONPATH and encoding, but **it shares the host user**. It could potentially access files readable by that user; it is not a sandbox for arbitrary untrusted applications. Docker daemon access was unavailable, so the diagram deliberately contains no container boundary. The provider path remains opt-in; a separate owner-authorized synthetic live-provider research evaluation occurred in Phase 11B, without changing release authority. The local bootstrap token identifies its possessor, not an externally verified reviewer.

Each candidate operation uses a SQLite `BEGIN IMMEDIATE` transaction. Ledger and lifecycle effects commit together, with unique payout identity. Cancellation and completion race through transactional run-state updates; a cancelled run cannot store a completed verdict or bundle. The local audit chain is tamper-evident under its trust assumptions, not immutable against a database administrator.

See [contract semantics](CONTRACT_SEMANTICS.md), [original CTDWS](CTDWS_ALGORITHM.md), [interaction extension](INTERACTION_DIRECTED_VERIFICATION.md), [evidence signing](EVIDENCE_SIGNING.md), [security review](FINAL_SECURITY_REVIEW.md) and [release readiness](../RELEASE_READINESS.md).

## Read-only research boundary

The Research Lab now also displays a reviewed [external Oscar case](V2E1_R1_PUBLICATION_SUMMARY.md) from a repository index. Its fixed API route computes local digest availability when retained owner-run files exist. It accepts no candidate URL, executable, upload, approval or release-decision input. Missing external artifacts are shown as unavailable. The original target, admission and reproduction evidence remain outside the repository and outside the authoritative bundle store.
The same read-only boundary projects four selected V2-C examples directly from its retained raw artifact. The browser displays all four final world observations and independent-property results, including reference/target agreement that conflicts with a separately coded property. No browser path from these research projections enters the authoritative gate.
The matched selection and oracle-ablation summaries follow that same boundary. Their fixed API projection verifies the corrected local result files against a retained SHA-256 manifest and the frozen protocol identity, then exposes tables and limitations only. These are local integrity checks, not signed execution attestations. The first result and its post-outcome correction are retained separately; no experimental classification is mapped into the approved V1 evidence bundle or gate.

The existing [OARCDA research consolidation](OARCDA_RESEARCH_CONSOLIDATION.md) documents four corresponding old/new reference/target worlds, separately coded semantic properties, response and raw-state observations, specification alternatives, replay and evidence gaps. Those local synthetic experiments are unsigned and share author-declared policy meaning. Their classifications do not flow into the authoritative `BASE_TRANSITION_V1` or `ENHANCED_INTERACTION_V2` gate.

## Experimental application adapter

The Phase 12 typed REST adapter and independently structured synthetic target run outside the authoritative worker path. Phase 16 exercised this adapter over a real local socket: the correct target matched, the authored stale-pending fault differed at the third operation, fresh-reset replay confirmed the same effect, and a stopped target yielded an unresolved transport failure. This is limited to `EXPERIMENTAL_LOCAL_HTTP_ONLY`; it does not establish arbitrary-application portability or grant V1 signed release authority. See [Phase 16 evidence](PHASE16_RELEASE_READINESS.md).

# V3 review projection boundary

The authenticated orchestration API adds a read-only `review.py` projection over validated change revisions and retained run evidence. The policy impact view links supported policy fields to existing planner obligation specifications. The coverage map lists the existing gate's required subcases and reports missing records as `NOT_EVALUATED`. The evidence-gap assistant produces deterministic explanations from those records. Neither projection invokes the target adapter or computes a release verdict. The existing gate remains the sole authority for `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2`; Research Lab and the unsigned review export remain outside that authority. See [V3 review workspace](V3_REVIEW_WORKSPACE.md).

## V4 decision-studio flow

```mermaid
flowchart LR
    Request[Validated policy revision] --> Simulator[Reference-only simulator]
    Request --> Review[Human interpretation review]
    Review --> Contract[Approved exact contract]
    Contract --> Gate[Existing bounded verification gate]
    Gate --> Bundle[Retained execution and signed evidence]
    Bundle --> Trace[Read-only traceability projection]
    Gate --> Passport[Unsigned release review passport]
    Trace --> Passport
```

`simulator.py` constructs only supported reference traces from validated snapshots and bounded minor-unit inputs. The new history query reads existing SQLite revisions. `review.py` projects exact run/contract identities, required subcases and observation availability into a graph; it never writes a run or recomputes a verdict. The Passport copies the existing gate decision and uses the pre-existing unsigned review export. [V4 Decision Studio](V4_DECISION_STUDIO.md) records limitations and API boundaries.

## Reviewer-to-release sequence

```mermaid
sequenceDiagram
    actor Owner as Policy reviewer
    participant UI as React workspace
    participant API as Authenticated FastAPI
    participant DB as SQLite orchestration store
    participant W as Allowlisted worker
    participant R as Reference model
    participant C as SQLite candidate
    participant G as Scoped assurance gate
    Owner->>UI: Enter requirement and validated policy revision
    UI->>API: Save draft; request offline analysis
    API->>DB: Store revision and source identities
    API->>R: Generate distinguishing reference experiment
    R-->>UI: Typed alternatives and expected outcomes
    Owner->>UI: Select interpretation and approve exact revision
    UI->>API: Authenticated approval request
    API->>DB: Bind reviewer, contract and revision identities
    Owner->>UI: Start bounded base or enhanced verification
    UI->>API: Start run for allowlisted candidate
    API->>W: Snapshot approved input and launch bounded job
    W->>R: Execute reference traces
    W->>C: Execute isolated synthetic fixture
    W-->>G: Observations, coverage and replay evidence
    G-->>DB: Persist PASS, HOLD or BLOCK and bundle
    API-->>UI: Retained run and signed envelope if configured
    UI->>API: Read advisory applicability and Passport projections
    API-->>UI: Version-specific links; no new verdict
```

The contract revision is immutable for a completed run; editing a change creates a new revision and requires new approval. The reference model and SQLite candidate are separate adapters behind the typed trace/observation interface, while planner variants are bounded strategies over that interface. The gate consumes coverage and confirmed findings; the read-only V3–V5 projections and Research Lab cannot call it with a browser-supplied result. These are implemented modular boundaries, not a claim of independent semantic authorship. The [independent review packet](INDEPENDENT_SEMANTICS_REVIEW_PACKET.md) asks an external reviewer to challenge the author's business interpretation before comparison with software outputs.

## V5 advisory evidence layer

The existing `simulator.py` now evaluates exact threshold boundaries using the same reference-only operation grammar; at most six amounts yield 24 reference worlds. `evidence_review.py` reads stored run, revision, approval, manifest and traceability projections to classify applicability, order review items and compare two retained runs. It has no write path and cannot invoke the candidate worker. The frontend places these results inside the existing release passport. Exact approved contract and scope bindings are required before subcase statuses are semantically compared; differing contracts get descriptive counts only. The existing gate alone determines PASS, HOLD or BLOCK. See [V5 evidence review](V5_EVIDENCE_REVIEW.md).

## V6 experimental second-domain boundary

`subscription_experiment.py` contains a separate typed membership policy, operation grammar and deterministic reference state machine. Its seven fixed histories compare previous and proposed grace policies. The existing authenticated FastAPI research boundary exposes bounded query values; the existing Research Lab renders decisions, policy identities and raw operation observations. These are the components reused across domains. Refund `TransitionContract`, CTDWS obligations, SQLite candidate, replay, approved contract store, signed bundle and gate remain refund-specific and are **not** generalized by this experiment.

```mermaid
flowchart LR
  subgraph EXPERIMENTAL[Experimental subscription path]
    REVIEWER[Authenticated reviewer] --> API[Read-only bounded research GET]
    API --> MEMBERSHIP[Typed subscription reference evaluator]
    MEMBERSHIP --> VIEW[Experimental comparison in Research Lab]
  end
  subgraph AUTHORITATIVE[Separate refund authority]
    GATE[Refund-only scoped release gate]
  end
```

There is no edge from the experimental path to the refund gate. A matching author-created [V6 case register](../benchmarks/V6_CROSS_DOMAIN_PROTOCOL.json) measures implementation consistency, not independent semantics or multi-domain assurance. See the [subscription semantics and review questions](V6_SUBSCRIPTION_EXPERIMENT.md).

## V10 advisory identity and evidence projection

```mermaid
flowchart LR
    DB[(SQLite revisions, feedback, approvals, runs)] --> CTX[Authenticated read context]
    BUNDLE[Retained run bundle] --> CTX
    CTX --> GRAPH[Bounded Assurance Trust Graph]
    CTX --> DOSSIER[Unsigned dossier]
    GRAPH --> DOSSIER
    GRAPH --> UI[Accessible record and link inspector]
    SIGNED[Existing signed envelope] --> VERIFY[Existing offline verifier]
    EXPECT[Separately supplied expected identities] --> VERIFY
    VERIFY --> INSPECT[Inspection-only result]
    GATE[Existing scoped refund gate] --> DB
```

`trust_graph.py` projects stable identifiers and source-backed relationships from retained records. It classifies absent or inconsistent bindings as advisory issues. The interactive view selects a record and exposes its relationship reasons and source identifiers. The dossier copies the graph's counts and issues; neither graph nor dossier computes a release verdict. The graph's `stored_gate_decision` is a copy of the completed gate result. A later UI disclosure control limits the initially visible links for high-degree nodes without removing any link.

The separate evidence inspector calls the existing `verify_envelope` function. The API compares caller-supplied expected signer, contract, build and scope identities to verified envelope bindings and reports missing or mismatched expectations. The server-configured public key is only as trustworthy as its independent provisioning. A signed envelope establishes cryptographic consistency relative to that key; it does not attest honest execution. Imported material, graph relationships, research observations and unsigned dossiers have no path to the gate. The final host browser journey exercised file upload, a matching identity set and a mismatched expected contract; see [V10 release status](V10_RELEASE_STATUS.md) for the narrower assertion inventory.

## V10 review sequence and persistence

```mermaid
sequenceDiagram
    actor Reviewer
    participant UI as Authenticated React workspace
    participant API as FastAPI parent
    participant DB as SQLite store
    participant Worker as Allowlisted synthetic worker
    participant Gate as Existing scoped gate
    Reviewer->>UI: Record revision-bound advisory response
    UI->>API: POST feedback with session and CSRF
    API->>DB: Append feedback under current revision
    Reviewer->>UI: Approve exact contract separately
    UI->>API: Authenticated approval
    API->>DB: Persist contract hash and approval event
    Reviewer->>UI: Explicitly associate matching feedback and clause
    UI->>API: POST association with exact identities
    API->>DB: Validate revision, approval, clause and duplicate link
    Reviewer->>UI: Start supported bounded verification
    UI->>API: POST run for allowlisted candidate and scope
    API->>Worker: Approved revision snapshot
    Worker-->>Gate: Reference and candidate observations
    Gate-->>DB: Persist result and evidence transactionally
    UI->>API: GET Trust Graph and unsigned dossier
    API->>DB: Read retained identities and records
    API-->>UI: Advisory relationships and copied stored verdict
    Reviewer->>UI: Supply signed envelope and separate expectations
    UI->>API: POST inspection-only request
    API-->>UI: Integrity and identity inspection, no gate write
```

SQLite stores revisions, approvals, run state, evidence, advisory feedback, explicit links and audit events. The reference and candidate implement the `ExecutionAdapter` protocol with separate state-transition code; bounded planner strategies construct supported traces; the gate consumes their observations. FastAPI owns authentication, revision validation, persistence and signing. The Trust Graph, applicability view, Research Lab and dossier are read projections. This is a ports-and-adapters arrangement for execution plus deterministic projection functions for review, not a general-purpose policy engine or graph-based release algorithm.

The current deployment is a single local process with a SQLite database and host-user worker. Session state is in memory; backup, key provisioning, concurrency and failover need explicit production design. Candidate execution and stored evidence are bounded by existing resource and request limits. Scaling to larger teams would require independently managed identity, trusted key distribution, durable job orchestration, database concurrency and isolated execution; none of those production properties has been validated by the local synthetic run. Cancellation and run completion use serialized persistence transitions, while advisory feedback and clause association validate the current revision before insertion.
