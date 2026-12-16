# V5 evidence-aware business change review

V5 extends the existing synthetic refund workflow. It adds advisory reference-policy analysis and retained-evidence review; it does not change approval, candidate verification, signed evidence or the deterministic release gate. The only authoritative scopes remain `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2`.

## Decision boundary explorer

Intent Review's policy simulator can evaluate the minor unit immediately below, exactly at and immediately above each old and proposed approval threshold. Duplicate amounts are removed, leaving at most six amounts. Each amount uses the existing `ReferenceModel(simulation=True)` for fresh and pending synthetic refunds under the selected supported pending interpretation. At most 24 reference worlds run per request. Exact integer minor units are used; the browser converts a decimal string without floating point. A speculative proposed limit changes only this reference comparison, not the stored policy or approval. A cap, role, multi-refund history or arbitrary application is outside this bounded explorer.

The endpoint is an authenticated, CSRF-protected `POST /api/changes/{id}/boundaries`. `release_authority=false` and `candidate_executed=false` are part of its response. The displayed decisions are expected reference behavior, never observed candidate behavior.

## Evidence dependency and freshness

Evidence & Reports now reads exact stored run/revision/contract/build relationships. A retained run is classified as bound to the current approved revision, bound to a previous revision, lacking an evidence identity, or unresolved. Similar policy text or amounts cannot transfer an older approval. The separate identity-availability label describes whether a report, measured candidate manifest and retained bundle are present. This classification does not authenticate execution or declare evidence reusable for a new contract.

The Release Readiness Passport retains the historical run's gate decision. Its review plan orders existing tasks: resolve unapproved intent, inspect a confirmed BLOCK, inspect a required HOLD subcase, or examine an absent observation link. These are advisory actions and do not complete a checklist, execute a target or change a gate result. PASS can coexist with a traceability projection that lacks a linked observation; the two statements are displayed separately rather than silently repairing the evidence.

Two stored runs of the same change can be compared. The Passport shows their gate decisions, exact contract and scope identities, bounded status counts, linked-observation counts and confirmed finding counts. Subcase status differences are only equated when both runs bind to the same approved contract and release scope. For different contracts or scopes, counts are descriptive and semantic subcase equivalence remains unresolved. This is not a fresh verification or a release decision.

## Data flow and authority

```mermaid
flowchart LR
  R[Stored requirement and policy revision] --> S[Reference-only boundary explorer]
  R --> A[Authenticated human approval]
  A --> C[Approved executable contract]
  C --> V[Bounded candidate and reference verification]
  V --> G[Authoritative scoped gate]
  G --> E[Retained run and signed evidence]
  E --> P[Advisory applicability, comparison and review plan]
  S -. no approval or release authority .-> P
  P -. cannot revise verdict .-> G
```

The advisory projections use the existing orchestration read paths and do not write to SQLite. Research Lab and the external Oscar case remain separate, unsigned research presentations; they cannot feed a release verdict. A local signature authenticates origin relative to the configured trusted key, not honest execution or independent semantic correctness.

## Frozen author-created validation

[`V5_ENGINEERING_MATRIX.json`](../benchmarks/V5_ENGINEERING_MATRIX.json) and its SHA-256 file freeze nine synthetic engineering cases: three threshold configurations and six identity/observation/comparison cases. Run:

```bash
(cd benchmarks && sha256sum -c V5_ENGINEERING_MATRIX.sha256)
python -m scripts.v5_validate_matrix --output /tmp/logicguard-v5-result.json
```

The runner refuses to overwrite an existing output. These cases establish implementation behavior under the supported grammar, not external generalization, statistical detection accuracy or independent semantic authorship. The machine-readable output retains per-case labels and measured processing times.

The first nine-case result is retained as [`benchmarks/raw/v5_engineering_20261216.json`](../benchmarks/raw/v5_engineering_20261216.json), with a separate SHA-256 file in the same directory. All nine labels matched; B1 and B2 used 24 reference worlds each, while the identical-threshold control used 12. The per-case wall times are local measurements only, without repetitions sufficient for a performance distribution.

The accepted guarded host run at `/tmp/logicguard-final-validation.G6CAAz/artifacts` completed both authenticated Chromium journeys after the exact-name Research Lab locator and presentation edits. Boundary, version-review and Research Lab views each measured 1440, 900 and 390 px with document width equal to viewport width and no reported overflow offenders. Its genuine screenshots and logs apply to the source copied by that run. The earlier `bpB56h` locator failure and `iJOLzK` sandbox bind failure are retained in the validation log.
