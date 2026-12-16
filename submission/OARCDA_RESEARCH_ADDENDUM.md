# LogicGuard research and competition addendum

This addendum supplements the preserved submission checkpoint; it does not authorize publication or replace the approved refund release scopes.

## Problem and implemented solution

Business-policy changes can make old-policy and new-policy fixed tests pass while a transaction crossing activation violates an approved transition rule. LogicGuard turns versioned, human-approved intent into bounded transition witnesses, executes an independent reference and allowlisted candidate, compares business state, ledger, responses and provenance, confirms findings by clean replay, and issues scoped PASS/HOLD/BLOCK decisions. The signed local evidence binds approved contract, candidate build and scope identity relative to a configured key. This is bounded synthetic refund assurance, not a proof of universal correctness.

The working **OARCDA** research direction adds an unsigned four-world lens: previous reference, previous target, updated reference and updated target, plus separately coded semantic properties and explicit evidence gaps. Its contribution is the integration and audit of supported contract changes and observations, not a claim that four-world comparison or mutation testing was invented here. The matched [comparison](../docs/OARCDA_MATCHED_COMPARISON.md) separates selection from oracle effectiveness. The honest negative finding is that fixed relevant plans beat delta-directed selection on the small authored pool; four-world comparison alone adds diagnostic information but no extra binary true positives over updated reference comparison. Independent properties expose shared reference/target failures, while auditing abstains where evidence is incomplete.

## Architecture and patterns

```mermaid
flowchart LR
  Req[Requirement and validated policy snapshots] --> Review[Intent experiments and authenticated review]
  Review --> Contract[Approved versioned contract]
  Contract --> Plan[CTDWS bounded planner]
  Plan --> Ref[Independent reference state machine]
  Plan --> Target[Allowlisted SQLite refund target]
  Ref & Target --> Verify[Semantic comparison and replay]
  Verify --> Gate[Scoped deterministic release gate]
  Gate --> Signed[Version-bound signed local evidence]
  Contract -. unsigned research .-> Worlds[Four-world OARCDA and properties]
  Worlds --> Lab[Read-only Research Lab]
  Lab -. no release authority .-> Gate
```

The modular monolith uses typed contracts as the boundary between intent and execution. Adapters isolate the demonstration target; reference and target do not import one another's normative decision logic. Immutable contract identities and append-oriented run evidence support audit and stale-approval rejection. A deterministic gate keeps the LLM and experimental research outside release authority. Source-level separation does not imply independent human semantic approval. See [architecture](../docs/ARCHITECTURE.md), [contract semantics](../docs/CONTRACT_SEMANTICS.md), [security model](../docs/LOCAL_SECURITY_MODEL.md) and [OARCDA consolidation](../docs/OARCDA_RESEARCH_CONSOLIDATION.md).

```mermaid
sequenceDiagram
  participant U as Reviewer
  participant I as Intent workflow
  participant P as Planner
  participant R as Reference
  participant T as Target
  participant G as Gate
  U->>I: Select and approve exact interpretation
  I->>P: Approved contract identity
  P->>R: Fresh typed transition trace
  P->>T: Equivalent fresh typed trace
  R-->>G: Expected business observations
  T-->>G: Actual observations and ledger
  G-->>U: Bounded PASS, HOLD or replay-confirmed BLOCK
```

## Judging evidence map

| Judging area | Demonstrable evidence | Honest boundary |
| --- | --- | --- |
| System design and architecture (30%) | Contract, independent reference, bounded planner, controlled worker, signed evidence, read-only research boundary. | Host-user subprocess is not a container sandbox. |
| Solution and innovation (25%) | Transition witness synthesis, executable intent clarification, replay/minimization, oracle-audited four-world research. | Matched study is same-author synthetic; no academic novelty or external accuracy claim. |
| Product-market fit (20%) | Authenticated reviewer workflow, actionable HOLD/BLOCK, findings, provenance and evidence export. | One supported production-like domain, synthetic fixtures and local identity. |
| Technical approach (15%) | Frozen protocols, retained raw comparison, negative controls and corrections; the authorized host run passed 214 backend tests and the synthetic PASS/BLOCK/HOLD browser journey. The post-correction offline frontend copy passed 13 tests, strict TypeScript and build. | Research Lab's 390 px overflow assertion failed before the correction; the corrected source still needs a fresh host browser check. |
| Security and scalability (10%) | Authenticated local approval, loopback binding, server allowlists, replay-bound signed evidence and resource gates. | No production multi-tenant security or independent runtime attestation. |

## Five-minute presentation and readiness

Use the [five-minute presenter guide](../docs/COMPETITION_DEMO_5_MIN.md) and [browser validation procedure](../docs/OARCDA_BROWSER_VALIDATION.md). The demo must obtain actual offline intent experiments, correct PASS, controlled BLOCK, replay and evidence from the running backend. Research Lab results are retained artifacts, not a live third-party scan. The authentic [Oscar case](../docs/V2E1_R1_PUBLICATION_SUMMARY.md) shows one owner-run direct API-level violation candidate repeated twice; it is **not** a LogicGuard detection and does not evaluate PR #4315 historical migration.

Before submission:

- [ ] Re-run the guarded host procedure on the corrected source after resource admission; inspect Research Lab screenshots at desktop, tablet and narrow widths and retain its full regression logs.
- [ ] Review the first and corrected matched comparison artifacts, protocol amendment, negative findings and local hash checks.
- [ ] Decide the repository's own-source license and review public file contents before any authorized publication.
- [ ] Record a genuine video of at most five minutes; inspect it for exposed token or signing-key material.
- [ ] Confirm README installation from a clean checkout and verify the final Git diff and staging list.
- [ ] Keep unsigned research and imported evidence outside signed release eligibility.

AI and open-source disclosure remains in [the preserved disclosure](AI_AND_OPEN_SOURCE_DISCLOSURE.md). Offline templates and the deterministic verifier do not require a model. Historical small live-model evaluation is not production AI accuracy. No external AI call was made for this addendum.
