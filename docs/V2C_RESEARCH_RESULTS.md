# V2-C oracle-audited relational contract-delta experiment

Status: **experimental, unsigned, same-author synthetic evaluation**. Parent checkpoint: `848127f53d9330b4480227c974ad8e475f697612`. This report covers a bounded refund approval-threshold change and an inventory full-only to partial-fulfilment change. It does not amend the authoritative V1 release gate.

## Prior work and question

[Software Change Contracts](https://dl.comp.nus.edu.sg/xmlui/handle/1900.100/3588) already formalizes intended program changes. [Differential Regression Testing for REST APIs](https://doi.org/10.1145/3395363.3397374) compares service and specification version axes. [Regression Verification](https://doi.org/10.1002/stvr.1472) and [Partition-Based Regression Verification](https://i.cs.hku.hk/~bruno/papers/icse2013.pdf) study relational program behavior and differential input partitions. [Testora](https://doi.org/10.1145/3744916.3764527) compares observed changes to natural-language intent. Relational specification, mutation, metamorphic testing and oracle cross-checks are established methods. The supplied Software Change Contracts PDF was inaccessible in this environment; the institutional record was verified. V2-C investigates their integration with explicit business deltas, four local worlds, independently coded properties and specification-discrimination evidence. No novelty or general correctness claim follows from this bounded experiment.

The pre-implementation semantics and threat assessment are in `docs/V2C_PREIMPLEMENTATION_ASSESSMENT.md`. The frozen protocol SHA-256 is `f80ba64f8c2021952bb299fe52ca7e059cbfd2c3f48fa831efc3e1ec0d54eaec`. Amendments V1 (`64665f52...`) and V2 (`673ecf43...`) were prepared before candidate fault outcomes. V3 (`55be2a24...`) records a post-outcome correction, V4 (`d5b13c88...`) adds an assisted specification-discrimination comparison, and V5 (`1d18e032...`) adds a post-outcome negative control. Their complete hashes are in adjacent `.sha256` files. The original protocol and first result were not rewritten.

## Semantic fragment and execution

A typed `RelationalDelta` binds two immutable experimental contract identities, an explicit authored approval provenance, changed and preserved clauses, permitted differences, forbidden collateral effects, initial-state correspondence and observation mapping. A `DeltaWitness` records family, obligation, operation identities and expected reference differentiation. A structural contract change alone does not authorize arbitrary business effects. The operation grammar is the existing bounded refund or inventory grammar; unrestricted requirements parsing, code rollback, distributed operations and production contracts are unsupported.

Refund: the old and new active-policy approval thresholds are 1,000,000→500,000 minor units (development) or 900,000→400,000 (same-author held-out). The aggregate cap remains 2,000,000. Inventory: the old rule permits only full fulfilment of the remaining reservation; the new rule permits partial fulfilment. Development and held-out receipts are 8 and 13. Confirmation, ownership, stock accounting, retry and terminal constraints are preserved. These are author-approved *experimental* deltas, not pre-existing production changes.

Each supported witness runs from corresponding fresh synthetic fixtures in four worlds: previous reference, updated reference, previous target, updated target. The inventory old/new reference guards and SQLite target guards are separately implemented around existing V2-B engines. Target implementations do not import their references. The report compares local response and selected business-state projections; policy identity strings and legitimately changed stock/approval states are not forced equal. Direct SQLite final state is also inspected to detect observation-normalization conflict where supported. Reference-output mutations are controlled output alternatives, not proven source defects. Unsupported operation/version combinations are rejected before four-world execution; they are not positive results.

The V2-B `CONFIRM_BYPASS` common-mode case was reproduced: reference and target both accepted fulfilment from PENDING, and property set v1 returned SATISFIED. Versioned inventory property v2 separately checks ordered accepted confirmation, matching reservation/owner and no invalidating terminal action before each accepted fulfilment. The bypass is VIOLATED under v2. Legitimate confirmed partial/full fulfilment, cancellation, rejected confirmation and idempotent retry controls are SATISFIED. The added property is justified by the authored inventory contract; it is not a universal oracle.

## Frozen cases, replay and classification

The original protocol has 16 case templates; V1 amendment adds four observation and coverage controls. Each runs in one development and one same-author held-out numerical configuration, for 40 case/configuration executions. Findings may be multidimensional in general. In this population each case had one primary finding:

| Finding | Refund | Inventory | Total |
|---|---:|---:|---:|
| EXPECTED_CHANGE | 2 | 2 | 4 |
| MISSING_CHANGE | 2 | 2 | 4 |
| UNINTENDED_REGRESSION | 2 | 2 | 4 |
| INHERITED_VIOLATION | 2 | 2 | 4 |
| RESOLVED_PRIOR_VIOLATION | 2 | 2 | 4 |
| ORACLE_CONFLICT | 2 | 2 | 4 |
| SHARED_SEMANTIC_VIOLATION | 2 | 2 | 4 |
| BOUNDED_PRESERVATION | 2 | 2 | 4 |
| OBSERVATION_CONFLICT | 2 | 2 | 4 |
| CHANGE_COVERAGE_GAP | 2 | 2 | 4 |

All 40 matched their same-author preregistered primary finding; this is expectation agreement, not independent classification accuracy. Development 20/20 and held-out 20/20. Correct-control cases did not generate fault findings in this population. All 40 two-attempt fresh-fixture replay groups were confirmed. Primary execution used 40 histories, 304 candidate and 304 reference operations. Replay used 80 histories, 608 candidate and 608 reference operations. The paired threshold and partial-fulfilment witnesses distinguish the approved change; preservation witnesses exercise ownership, terminal, retry and history interactions without equating entire state snapshots.

The original frozen first result is `benchmarks/raw/v2c_frozen_first_result.json` (SHA-256 `45f257d63a0bc7fc0df09386678ba2226fb27381e19b6698855bbee2dae7ff69`). Post-outcome audit found two implementation errors: classification of unrelated old and new property violations as inherited, and sealing a record before adding its final metadata. A failing regression and its output were retained in `benchmarks/raw/v2c_before_correction_test_output.txt`. The narrowly corrected exploratory rerun is `benchmarks/raw/v2c_corrected_exploratory.json` (SHA-256 `57d03e93d3eda5d047ca66e345c60bf05ee325b2c27fa1755532ad689366ce02`). The 40 frozen findings were unchanged, but mixed old/new fault evidence is now `UNINTENDED_REGRESSION` plus `UNRESOLVED_INHERITANCE`, not a claimed shared defect. Complete records are resealed after metadata. An inherited finding still means a matching *property-violation identity*, not proof of identical source-code cause.

Evidence records bind contract and delta identities, four world identities, initial correspondence, operation order, observations, properties, coverage and replay. An internal SHA-256 detects accidental changes but is not a signature. `verify_against_case` additionally needs a trusted external digest and frozen case and rejects changed delta, candidate, mapping or missing property evidence. It is inspection-only and cannot satisfy V1 signed evidence rules.

## Equal-information selector comparison

Twelve applicable case/configuration pairs (expected change, missing change and regression in two domains × two numerical configurations) share the same reachable witness pool and public delta. No selector receives hidden candidate fault identity. One random seed yields a run; three seeds give 36 runs, not independent defects. The table records detection runs, attempted histories and candidate operations, including setup, within the declared history budget. Exhaustive means deterministic enumeration of this finite pool only.

| History budget | Fixed | Random (3 seeds) | Bounded exhaustive | Obligation directed | Relational delta directed |
|---:|---|---|---|---|---|
| 1 | 8/12; 12 histories; 84 ops | 4/36; 36; 324 | 0/12; 12; 102 | 4/12; 12; 132 | 8/12; 12; 84 |
| 3 | 12/12; 20; 144 | 16/36; 92; 744 | 7/12; 33; 292 | 10/12; 26; 240 | 10/12; 20; 164 |
| 6 | 12/12; 20; 144 | 36/36; 128; 1,032 | 12/12; 42; 352 | 12/12; 29; 262 | 12/12; 23; 186 |

The relational selector ties fixed at budget 1, misses two inventory owner-regression configurations at budget 3, and uses more operations than fixed at budget 6. **No general selection advantage was demonstrated.** The small authored pool, fixed ordering, few seeds and shared witness construction limit interpretation. Candidate executions under selectors: 517 histories, 4,286 candidate operations and 4,286 reference operations. Reference and candidate costs are counted separately in the artifact. Planning cost is distinct from execution cost.

## Specification alternatives and an unresolved common-mode failure

A separate assisted discrimination study reveals each controlled alternative's mutated clause identity to the assisted selector; it is **not** the equal-information fault-detection study. Across three alternatives, two configurations and three seeds, 144 selector rows were evaluated. At budget 1: fixed 4/6 pairs, random 6/18 runs, exhaustive 1/6, obligation 2/6, delta 4/6, mutation-assisted 6/6. At budget 6 every method distinguished every applicable pair (random 18/18 seed-runs). This shows that clause identity helps in this finite pool when provided; it is privileged information. Artifact: `benchmarks/raw/v2c_spec_discrimination.json` (SHA-256 `7de1ba2e44d7b03447550b3003c71efc77d6f13e1980f7c7c2dcea6a83bcb86c`). These are specification-discrimination counts, not application defect detections.

A separately labelled post-outcome negative control makes updated inventory target and reference both accept a repeated COMPLETE response with unchanged final state. Differential comparison agrees and all four property-v2 world results are SATISFIED; two replay attempts confirmed the same behavior. This is an authored response-level controlled output mutation, not a production target defect. It demonstrates an oracle gap outside the current property fragment, despite the new confirmation property. Artifact: `benchmarks/raw/v2c_terminal_negative_exploratory.json` (SHA-256 `c81bc3fb327f2b01e06d9a00aff1b18939c15b49aa6a591218fd1f7e12540b04`). The frozen results remain unchanged. No complete specification-adequacy claim is justified.

## Cost, security and limitations

The corrected 40-case/replay/selector run took 2.448 seconds total on this host: primary execution 0.145 seconds, replay 0.310 seconds, selector execution 1.875 seconds and selector planning 0.0021 seconds; peak RSS 47,177,728 bytes. The assisted specification run took 0.175 seconds total, 0.069 seconds of reference execution, peak RSS 45,346,816 bytes. The post-outcome terminal negative run took 0.017 seconds, peak RSS 33,423,360 bytes. These are single local measurements, not comparative performance guarantees. SQLite fixtures are synthetic and local. Reference and property semantics share author assumptions, so correlated mistakes remain possible. Human review remains necessary. No experimental result is signed, production-facing or release-authorizing. Unsupported grammars and missing required observations are not counted as conforming. There is no general natural-language contract interpretation, external target validation or independent external review.

## Reproduction

From the V2-C checkout, use the isolated host Python environment and `PYTHONPATH=.`. Verify frozen inputs with `sha256sum -c docs/V2C_FROZEN_PROTOCOL.sha256 docs/V2C_PROTOCOL_AMENDMENT_V{1,2,3,4,5}.sha256` (expand braces explicitly if the shell does not expand within filenames). Run focused tests with `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. [privately retained owner path] -m pytest -q tests/test_v2c_contract_delta.py`. The retained JSON artifacts and adjacent amendment hashes, rather than rerun outputs, are the recorded results. `scripts/v2c_contract_delta_experiment.py`, `scripts/v2c_spec_discrimination.py` and `scripts/v2c_terminal_negative.py` reproduce separately and should write to new names if raw evidence is to be retained. Recheck artifact hashes before review. No live model, production system or external payment service is involved.

## Final validation on this checkout

The isolated host Python environment ran `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. [privately retained owner path] -m pytest -q`: **196 passed**, no failures or skips (29.07 seconds). This includes the V2-C focused regressions and the existing backend suite. In-memory `compile()` succeeded for 122 backend/script Python files. The frontend was copied to a fresh `/tmp/logicguard-v2c-frontend.*` directory, installed with `npm ci --offline --no-audit --no-fund --ignore-scripts`, and ran `npm test` (**7 passed**), `npm run typecheck` and `npm run build` successfully. `git diff --cached --check` passed. `gitleaks protect --staged --redact --no-banner` found no leaks in the intended staged changes; this is a staged-content scan, not a full historical secret audit. The original dirty repository remained at `f45932d738f12beec1f09c913bf631fd55527538` with 102 status entries. The protected V1, Phase 16, V2-A and V2-B references were not updated.
