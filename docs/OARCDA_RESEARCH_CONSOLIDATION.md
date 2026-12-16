# Oracle-audited relational contract-delta assurance (OARCDA)

**Working research direction, not a new release scope or demonstrated worldwide novelty.** The implementation is the existing V2-A independent-property experiment, V2-B inventory binding, V2-C four-world relational evaluator and V2-D response/evidence-lineage follow-up. This document consolidates them; it does not introduce a parallel assurance engine. Authoritative decisions remain limited to `BASE_TRANSITION_V1` and `ENHANCED_INTERACTION_V2`.

## Architecture and trust boundaries

```mermaid
flowchart LR
  C[Author-approved experimental old/new contracts and typed delta] --> W[Bounded witness pool]
  W --> R0[Previous reference]
  W --> T0[Previous target]
  W --> R1[Updated reference]
  W --> T1[Updated target]
  R0 & T0 & R1 & T1 --> P[Separately coded properties and raw observations]
  R0 & T0 & R1 & T1 --> D[Relational comparison]
  P & D --> F[Unsigned findings, replay and evidence gaps]
  F -. no authority .-> G[Authoritative V1 release gate]
```

The four worlds use corresponding fresh fixtures and the same typed operation identities. The previous-reference/previous-target comparison tests old behavior; updated-reference/updated-target tests candidate conformance; reference and target cross-version projections test intended change and collateral effects. `RelationalDelta` declares changed, preserved, added and removed obligations, permitted differences, forbidden collateral effects, observation mapping and initial-state correspondence. Unsupported operation/version combinations are rejected before execution. The inventory reference, SQLite target and property checker are separately coded. The refund checker does not import `ReferenceModel`. These are source-independence boundaries, **not independently authored policy semantics**.

```mermaid
sequenceDiagram
  participant Plan as Typed delta and witness
  participant PR as Previous reference
  participant PT as Previous target
  participant UR as Updated reference
  participant UT as Updated target
  participant Check as Relational and property checks
  Plan->>PR: Fresh fixture + operations
  Plan->>PT: Corresponding fresh fixture + operations
  Plan->>UR: Fresh fixture + operations
  Plan->>UT: Corresponding fresh fixture + operations
  PR-->>Check: Per-operation response and state
  PT-->>Check: Per-operation response and state
  UR-->>Check: Per-operation response and state
  UT-->>Check: Raw and normalized observations
  Check-->>Plan: Unsigned classification, gaps and replay evidence
```

## Classification and evidence rule

The [V2-C runner](../backend/app/experimental/contract_delta/runner.py) distinguishes `EXPECTED_CHANGE`, `MISSING_CHANGE`, `UNINTENDED_REGRESSION`, `INHERITED_VIOLATION`, `RESOLVED_PRIOR_VIOLATION`, `BOUNDED_PRESERVATION`, `ORACLE_CONFLICT`, `SHARED_SEMANTIC_VIOLATION`, `OBSERVATION_CONFLICT`, `CHANGE_COVERAGE_GAP` and `UNRESOLVED`. Mixed old/new property identities receive `UNRESOLVED_INHERITANCE` rather than a false inherited-root-cause claim. The evaluator retains four per-operation world traces, property outcomes, raw final-state checks and operation IDs. It records a self-computed integrity hash; trusted external digest and case binding are required for a stronger inspection check. Neither hash is an origin signature. Experimental findings require human review and cannot be promoted into signed release decisions.

An intended behavior change needs an approved delta and a valid witness whose old/new reference outcomes differ at the declared boundary. Preserved behavior needs an applicable preservation witness and complete observations. Reference disagreement means the independent property rejects a reference expectation. A shared violation means reference and target agree but both violate a separately coded property; it is not proof of the property's independent correctness. Missing raw state, unsupported grammar or unresolved interpretation stays inconclusive. Operation **response** semantics matter: a repeated successful `COMPLETE` response with no new state effect can be forbidden by a strict contract even when financial or stock state is unchanged.

## What the retained evaluations actually show

| Existing study | Declared population and measured outcome | Negative or interpretive limit |
| --- | --- | --- |
| V2-A oracle audit | Seven controlled worlds × three configurations: 21 classifications; 12 two-attempt replay pairs confirmed. | A rejected-refund common-mode fault was incorrectly accepted by differential comparison **and** the original property set. Post-outcome terminal property is a separate version. |
| V2-B inventory transfer | 38 first-pass histories, 168 candidate operations; 20 two-attempt replay groups confirmed. | Shared confirmation bypass was missed by property v1. Inventory semantics required domain-specific code and author interpretation. |
| V2-C relational delta | 40 case/configuration executions matched same-author preregistered primary labels; 40 two-attempt replay groups confirmed; 304 first-pass candidate and 304 reference operations. | The post-outcome corrected result preserves the original 40 labels but fixes mixed-violation classification and evidence sealing. A repeated-`COMPLETE` common-mode response escaped property v2. |
| V2-D response/lineage follow-up | Strict response property v3 distinguishes the retained repeated-`COMPLETE` case; corrected incremental engine matched cache-bypassing B0 in 150/150 declared comparisons. | Under an alternate `IDEMPOTENT_SUCCESS` contract, the same no-effect response is valid. No efficiency advantage over the simpler exact-input design was established. |
| E1-R1 authentic Oscar | 40 custom history records, 20 agreeing replay pairs, one direct API-level violation candidate observed twice on pre-#4260 A. | **Zero LogicGuard-attributable detections.** No full merchant paid-status workflow or #4315 historical migration test. |

Source reports and raw artifacts: [V2-A](V2A_RESEARCH_RESULTS.md), [V2-B](V2B_CROSS_DOMAIN_RESULTS.md), [V2-C](V2C_RESEARCH_RESULTS.md), [V2-D](V2D_RESEARCH_RESULTS.md), and [E1-R1](V2E1_R1_PUBLICATION_SUMMARY.md). Original negative and corrected exploratory artifacts remain separate. Repeated seeds, replays and repeated scenario observations are not independent defects.

### Existing equal-information selector comparison

V2-C compares **five** selectors on twelve applicable case/configuration pairs and the same finite witness pool. At history budget three: fixed relevant plans detected 12/12 with 20 histories and 144 candidate operations; three seeded random runs detected 16/36 with 92 histories and 744 candidate operations; bounded pool enumeration detected 7/12 with 33 histories and 292 operations; obligation-directed detected 10/12 with 26 histories and 240 operations; relational delta-directed detected 10/12 with 20 histories and 164 operations. At budget six all methods detected their applicable runs, and fixed used fewer operations than delta-directed. This is **test selection**, not oracle effectiveness. “Exhaustive” here enumerates a finite witness pool, not all application histories. The later mutation-assisted selector receives privileged clause identity and is not pooled with this comparison. No general delta-directed superiority was demonstrated.

Standalone properties, pure differential checks and combined relational/property outcomes are evidenced by controlled V2-A/V2-C worlds, but they were **not** run as a seven-method equal-budget detection benchmark. Hypothesis stateful testing is also absent from that matched protocol. A seven-way performance ranking would be invalid on the retained data. Keep this gap explicit until a predeclared common-case matrix, equal operation vocabulary, shared oracle/fixture protocol, seeds, budgets and cost accounting are executed.

The later [matched consolidation study](OARCDA_MATCHED_COMPARISON.md) now separates a six-selector equal-information finite-pool experiment from a five-configuration semantic-oracle ablation on 40 identical author-created histories. Its Hypothesis state machine schedules existing typed histories rather than freely generating business-operation sequences, so it does not fill the broader stateful-generation gap. The study found no delta-directed selection superiority; four-world comparison alone added diagnostic labels but no binary true positives beyond updated reference comparison. Independent properties found common-mode violations. Oracle auditing abstained on twelve target-correct rows with insufficient or conflicting evidence. The first completed result, correction amendment and corrected result remain separately retained. No seven-method single-axis performance ranking is claimed.

## Oracle adequacy and unresolved interpretation

The rejected-refund reopening, confirmation bypass and repeated-`COMPLETE` controls show three different gaps. In each, reference-target agreement alone failed to establish correctness. The first two were later detected by separately versioned properties derived from authored clauses. The repeated-`COMPLETE` response is ambiguous until the permitted response rule is selected; strict completion and idempotent success are both coherent supported experimental interpretations. Mutation discrimination shows that a witness distinguishes specified alternatives within its pool; it **does not** prove the chosen specification is true or complete. A property checker sharing author assumptions can repeat the same semantic mistake as a reference model.

## Adoption and research decision

The existing deterministic verification CLI and browser workspace remain the supported local product. OARCDA is an unsigned research lens for reviewers: inspect a typed delta, four corresponding histories, independent-property findings, raw/normalized state, replay and explicit gaps. It must not alter an approved contract, call an LLM for normative judgment, or expand V1 release authority. The later [corrected matched comparison](OARCDA_MATCHED_COMPARISON.md) separates selector performance from oracle effectiveness on an author-created finite pool. Next scientific validation requires independently reviewed semantic requirements, fuller raw state access, and a genuinely generative stateful comparison.
